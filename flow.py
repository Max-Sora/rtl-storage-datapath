"""Windows-local Icarus/VPI driver. Explicit simulator process and XML checks."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from cocotb_tools import config
import find_libpython

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
TOOLS = Path(os.getenv("OSS_CAD_SUITE", ROOT/".tools/oss-cad-suite"))
LIBS = Path(config.libs_dir)
ENV = dict(os.environ)
ENV.update(PATH=os.pathsep.join(map(str, [LIBS, TOOLS/"bin", TOOLS/"lib",
                       Path(sys.base_prefix), Path(sys.executable).parent, ENV["PATH"]])),
           LIBPYTHON_LOC=find_libpython.find_libpython(),
           PYGPI_PYTHON_BIN=sys.executable,
           PYTHONPATH=os.pathsep.join(map(str,[ROOT/"tests",ROOT])),
           COCOTB_RANDOM_SEED="314159", COCOTB_ANSI_OUTPUT="0",
           TOPLEVEL_LANG="verilog", PYTHONIOENCODING="utf-8")


def command(log, args, extra=None, expect_failure=False, limit=180):
    base=ENV
    if args[0] in ("ecppack","ecpunpack"):
        base=dict(os.environ,PATH=os.pathsep.join([str(TOOLS/"bin"),str(TOOLS/"lib"),os.environ["PATH"]]))
    p=subprocess.run([TOOLS/"bin"/(args[0]+".exe"),*args[1:]],env={**base, **(extra or {})},stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT,text=True,errors="replace",timeout=limit)
    with Path("logs",log+".txt").open("a",encoding="utf-8") as fh:
        print("$",subprocess.list2cmdline(list(map(str,args))),file=fh)
        print(p.stdout,"exit",p.returncode,file=fh)
    if (p.returncode!=0)!=expect_failure:
        raise RuntimeError(f"{log} exit {p.returncode}\n{p.stdout[-2000:]}")
    return p.stdout


def sim(label, top, sources, module, opts=(), env=None, fail=False):
    target = "build/"+label+".vvp"
    xml=Path("raw",label+".xml")
    xml.unlink(missing_ok=True)
    Path("logs",label+".txt").write_text("",encoding="utf-8")
    command(label,["iverilog","-g2012","-Wall","-s",top,"-o",target,*opts,*sources])
    cmd=["vvp","-M",str(LIBS),"-m","cocotbvpi_icarus",target,f"+wave=waves/{label}.vcd"]
    result=command(label,cmd,dict(COCOTB_TEST_MODULES=module,COCOTB_TOPLEVEL=top,
                        COCOTB_RESULTS_FILE=str(xml.resolve()), **(env or {})))
    if not xml.exists():
        raise RuntimeError(result[-3000:])
    suite=ET.parse(xml)
    if len(suite.findall(".//testcase"))!=1 or bool(suite.findall(".//failure"))!=fail or suite.findall(".//error"):
        raise AssertionError(result[-2500:])
    return result


