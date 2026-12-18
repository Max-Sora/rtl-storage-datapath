import {
	readFileSync as read,
	writeFileSync as write,
	mkdirSync,
	readdirSync,
} from "node:fs";
import { resolve, join } from "node:path";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";
process.chdir(import.meta.dirname);
const out = "docs/images",
	file = (_, n) => n,
	data = (_, n) => read(n, "utf8").replace(/^\uFEFF/, "");
const csv = (i, n) => {
	const [h, ...rows] = data(i, n).trim().split(/\r?\n/);
	const keys = h.split(",");
	return rows.map((r) =>
		Object.fromEntries(r.split(",").map((v, j) => [keys[j], v])),
	);
};
const col = (a, k) => a.map((x) => +x[k]),
	sum = (a, k) => col(a, k).reduce((s, x) => s + x, 0),
	min = (a, k) => Math.min(...col(a, k)),
	max = (a, k) => Math.max(...col(a, k));
const fmt = (x, d = 2) => Number(x).toFixed(d),
	f = (x) => +fmt(x),
	esc = (x) =>
		String(x)
			.replaceAll("&", "&amp;")
			.replaceAll("<", "&lt;")
			.replaceAll(">", "&gt;");
const navy = "#102a45",
	ink = "#183650",
	muted = "#475f76",
	teal = "#007866",
	blue = "#225bca",
	orange = "#bc430d",
	grid = "#d7e2ec",
	bg = "#f6f9fc",
	pale = "#e1f4ef",
	sand = "#fff0df",
	white = "#fff";
const rect = (x, y, w, h, c, r = 0) =>
	'<rect x="' +
	f(x) +
	'" y="' +
	f(y) +
	'" width="' +
	f(w) +
	'" height="' +
	f(h) +
	'" rx="' +
	r +
	'" fill="' +
	c +
	'"/>';
const txt = (x, y, s, size = 20, c = ink, w = 500, a = "start") =>
	'<text x="' +
	f(x) +
	'" y="' +
	f(y) +
	'" text-anchor="' +
	a +
	'" fill="' +
	c +
	'" font-size="' +
	size +
	'" font-weight="' +
	w +
	'">' +
	esc(s) +
	"</text>";
const mid = (x, y, s, size = 20, c = ink, w = 600) =>
	txt(x, y, s, size, c, w, "middle");
const line = (x, y, u, v, c = grid, w = 1, d = "") =>
	'<path stroke="' +
	c +
	'" stroke-width="' +
	f(w) +
	'" ' +
	(d ? 'stroke-dasharray="' + d + '"' : "") +
	' d="M' +
	f(x) +
	" " +
	f(y) +
	" L" +
	f(u) +
	" " +
	f(v) +
	'" />';
const dot = (x, y, r, c, stroke = white, w = 2) =>
	'<circle cx="' +
	f(x) +
	'" cy="' +
	f(y) +
	'" r="' +
	r +
	'" fill="' +
	c +
	'" stroke="' +
	stroke +
	'" stroke-width="' +
	w +
	'"/>';
const path = (pts, c, w = 4, d = "") =>
	'<polyline points="' +
	pts.map((p) => p.map(f).join(",")).join(" ") +
	'" fill="none" stroke="' +
	c +
	'" stroke-width="' +
	w +
	'" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="' +
	d +
	'"/>';
const svg = (s, w = 800, h = 480) =>
	'<svg xmlns="http://www.w3.org/2000/svg" width="' +
	w +
	'" height="' +
	h +
	'" viewBox="0 0 ' +
	w +
	" " +
	h +
	'" font-family="Arial, sans-serif">' +
	s +
	"</svg>";
const save = (n, s, h = 480) => write(join(out, n + ".svg"), svg(s, 800, h));
const frame = (title, scope, h = 480) =>
	rect(0, 0, 800, h, bg) +
	txt(30, 42, title, 28, navy, 700) +
	txt(30, 74, scope, 19, muted);
const legend = (x, y, c, s, d = "") =>
	line(x, y - 6, x + 34, y - 6, c, 5, d) + txt(x + 45, y, s, 20, c, 700);
const scale = (a, b, c, d) => (x) => c + ((x - a) * (d - c)) / (b - a);
function gridXY(X, Y, xs, ys, x1 = 92, x2 = 758, yt = 134, yb = 396) {
	return (
		xs
			.map(
				(x) => line(X(x), yt, X(x), yb) + mid(X(x), yb + 28, x, 19, muted, 500),
			)
			.join("") +
		ys
			.map(
				(y) =>
					line(x1, Y(y), x2, Y(y)) +
					txt(x1 - 12, Y(y) + 7, y, 19, muted, 500, "end"),
			)
			.join("")
	);
}
const rtl = csv(5, "reports/totals.csv");
assert.deepEqual(
	["cycles", "push", "pop", "flushed", "end_queued"].map((k) => sum(rtl, k)),
	[30000, 20475, 18788, 858, 829],
);
{
	const demo = csv(5, "raw/demo.csv"),
		rtlText = data(5, "rtl/storage_path.sv");
	assert.ok(rtlText.includes("wire fire = m_valid && m_ready;"));
	assert.equal(demo[6].crc_hex, "CBF43926");
	let a = frame(
		"A packet survives two stalls",
		"RTL simulation   /   ASCII 123456789   ·   Samples at rising edges",
	);
	for (const [i, row] of demo.entries()) {
		const x = 158 + i * 76,
			stall = row.m_valid === "1" && row.m_ready === "0";
		if (stall || row.pop === "1")
			a += rect(x, 104, 76, 278, stall ? sand : pale);
		a += line(x, 103, x, 384) + mid(x + 38, 130, row.time_ns, 21, muted);
		a += mid(
			x + 38,
			365,
			stall ? "hold" : row.pop === "1" ? "read" : "–",
			20,
			stall ? orange : teal,
			700,
		);
	}
	a += txt(28, 130, "Edge (ns)", 20);
	for (const [j, [s, k]] of [
		["Input push", "push"],
		["m_valid", "m_valid"],
		["m_ready", "m_ready"],
		["Output pop", "pop"],
		["crc_valid", "crc_valid"],
	].entries()) {
		const y = 173 + j * 39;
		a +=
			txt(27, y - 4, s, 19, ink, 600) +
			path(
				demo.flatMap((r, i) => [
					[158 + i * 76, y - 21 * r[k]],
					[234 + i * 76, y - 21 * r[k]],
				]),
				j === 4 ? teal : blue,
				3,
			);
	}
	a +=
		rect(27, 399, 746, 60, navy, 9) +
		txt(
			46,
			437,
			"75 ns    /    m_last = 1    ·    m_keep = 0001",
			20,
			white,
			600,
		) +
		txt(752, 437, "CRC   0x" + demo[6].crc_hex, 23, "#88f5da", 700, "end");
	save("packet", a);
	a = frame(
		"Where the checksum advances",
		"Schematic illustration   /   storage_path   ·   Single clock",
	);
	function block(x, y, w, h, t, l, c = navy) {
		return (
			rect(x, y, w, h, c, 10) +
			mid(x + w / 2, y + 36, t, 22, white, 700) +
			mid(x + w / 2, y + 67, l, 18, white, 500)
		);
	}
	const arrow = (x, y, u, v, c = blue) =>
		line(x, y, u, v, c, 3) +
		path(
			x === u
				? [
						[u - 7, v - 10],
						[u, v],
						[u + 7, v - 10],
					]
				: [
						[u - Math.sign(u - x) * 9, v - 7],
						[u, v],
						[u - Math.sign(u - x) * 9, v + 7],
					],
			c,
			3,
		);
	a +=
		block(26, 122, 161, 90, "s_data", "32 bits") +
		block(296, 122, 205, 90, "sync_fifo", "70 bits / word") +
		block(612, 122, 161, 90, "m_data", "32 bits");
	for (const [x, u, p] of [
		[187, 296, "s_"],
		[501, 612, "m_"],
	])
		a +=
			arrow(x, 148, u, 148) +
			mid((u + x) / 2, 133, p + "valid", 18, blue) +
			arrow(u, 184, x, 184, teal) +
			mid((u + x) / 2, 209, p + "ready", 18, teal);
	a +=
		line(599, 148, 599, 243, blue, 3) +
		dot(599, 148, 5, blue) +
		line(599, 243, 159, 243, blue, 3) +
		arrow(159, 243, 159, 311) +
		arrow(599, 243, 599, 311) +
		rect(207, 225, 304, 36, bg) +
		mid(359, 250, "fire = m_valid && m_ready", 21, blue);
	a +=
		block(30, 313, 259, 88, "packet_fsm", "last · keep · bypass", teal) +
		arrow(289, 357, 441, 357) +
		mid(365, 341, "skip", 18, blue) +
		mid(365, 383, "bad_mask", 18, blue) +
		block(
			441,
			313,
			328,
			88,
			"crc32_check",
			"data · keep · last · expected",
			blue,
		);
	a += mid(
		401,
		445,
		"Outputs    /    crc_value    ·    crc_valid    ·    crc_error    ·    format_error",
		20,
		ink,
		600,
	);
	save("datapath", a);
}
