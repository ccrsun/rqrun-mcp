import json

P = '/workspace/rq-dashboard/index.html'
h = open(P, encoding='utf-8').read()
rl = json.load(open('/workspace/.rq-mcp/rl.json', encoding='utf-8'))

i = h.index('const DATA = ') + len('const DATA = ')
j = h.index(';\n', i)
d = json.loads(h[i:j])
d.pop('runs', None)
d['rl'] = rl
h = h[:i] + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + h[j:]

old_hint = '选择两个时段，按区间内训练次序对齐；点为该次训练的即时跑力'
new_hint = '横轴为区间内第 n 天（自各自起始日算）；曲线为 RQ 跑力（训练后更新）'
assert old_hint in h
h = h.replace(old_hint, new_hint, 1)

start = h.index('const RUNS = (DATA.runs || [])')
end = h.index('document.querySelectorAll(".tabs button").forEach(function (btn) {')
js = r'''const RLH = (DATA.rl || []).filter(function (r) { return r && r.d && r.rl > 0; });

function cmpShift(iso, days) {
  const t = new Date(iso + "T00:00:00");
  t.setDate(t.getDate() + days);
  return t.toISOString().slice(0, 10);
}
function cmpDays(a, b) {
  return Math.round((new Date(b + "T00:00:00") - new Date(a + "T00:00:00")) / 864e5);
}
function cmpPick(a1, a2) {
  return RLH.filter(function (r) { return r.d >= a1 && r.d <= a2; });
}
function cmpSeries(rows, a1, span) {
  const arr = new Array(span).fill(null);
  rows.forEach(function (r) {
    const i = cmpDays(a1, r.d);
    if (i >= 0 && i < span) arr[i] = { value: r.rl, d: r.d };
  });
  return arr;
}
function cmpKpis(rows) {
  const n = rows.length;
  const rls = rows.map(function (r) { return r.rl; });
  const avg = n ? rls.reduce(function (a, b) { return a + b; }, 0) / n : null;
  const mx = n ? Math.max.apply(null, rls) : null;
  const mn = n ? Math.min.apply(null, rls) : null;
  const dl = n > 1 ? rls[n - 1] - rls[0] : null;
  function cell(k, v) {
    return '<div class="cmp-kpi"><span>' + k + '</span><b>' + v + '</b></div>';
  }
  return cell("跑力 起 → 末", n ? rls[0].toFixed(1) + " → " + rls[n - 1].toFixed(1) : "-") +
    cell("区间均值", avg == null ? "-" : avg.toFixed(1)) +
    cell("最高 / 最低", n ? mx.toFixed(1) + " / " + mn.toFixed(1) : "-") +
    cell("区间变化", dl == null ? "—" : (dl > 0 ? "+" : "") + dl.toFixed(1));
}
function cmpRender() {
  const val = function (id) { return document.getElementById(id).value || ""; };
  const a1 = val("cmp-a1"), a2 = val("cmp-a2"), b1 = val("cmp-b1"), b2 = val("cmp-b2");
  if (!a1 || !a2 || !b1 || !b2) return;
  const A = cmpPick(a1, a2), B = cmpPick(b1, b2);
  const span = Math.max(cmpDays(a1, a2), cmpDays(b1, b2)) + 1;
  const P = palette();
  document.getElementById("a-kpis").innerHTML = cmpKpis(A);
  document.getElementById("b-kpis").innerHTML = cmpKpis(B);
  document.getElementById("a-info").textContent = A.length + " 天有记录";
  document.getElementById("b-info").textContent = B.length + " 天有记录";
  document.getElementById("cmp-range").textContent =
    "A " + a1.slice(5) + "→" + a2.slice(5) + " · B " + b1.slice(5) + "→" + b2.slice(5);

  const base = baseText(P);
  const opt = Object.assign(base, {
    color: [P.c[0], P.c[1]],
    tooltip: Object.assign(base.tooltip, {
      trigger: "axis",
      formatter: function (ps) {
        const rows = ps.filter(function (p) { return p.data && p.data.value != null; });
        if (!rows.length) return "";
        return rows.map(function (p) {
          return p.marker + p.seriesName + "：" + p.data.value + "（" + p.data.d.slice(5) + "）";
        }).join("<br>");
      }
    }),
    legend: Object.assign(base.legend, { data: ["区间 A", "区间 B"] }),
    grid: { top: 34, left: 46, right: 20, bottom: 34 },
    xAxis: {
      type: "category", boundaryGap: false,
      data: Array.from({ length: span }, function (_, i) { return String(i + 1); }),
      axisTick: { show: false }, axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { fontSize: 10.5, color: P.text, hideOverlap: true }
    },
    yAxis: {
      type: "value", scale: true, name: "跑力",
      nameTextStyle: { fontSize: 10, color: P.muted },
      axisLabel: { fontSize: 10.5, color: P.text },
      splitLine: { lineStyle: { color: P.grid } }
    },
    series: [
      { name: "区间 A", type: "line", data: cmpSeries(A, a1, span), connectNulls: true,
        symbolSize: 4, lineStyle: { width: 2 } },
      { name: "区间 B", type: "line", data: cmpSeries(B, b1, span), connectNulls: true,
        symbolSize: 4, lineStyle: { width: 2, type: "dashed" } }
    ]
  });
  getChart("cmp-chart").setOption(opt, true);
}
function cmpInit() {
  if (!RLH.length) return;
  const last = RLH[RLH.length - 1].d;
  const a2 = last, a1 = cmpShift(a2, -44);
  const b2 = cmpShift(a1, -1), b1 = cmpShift(b2, -44);
  const set = function (id, v) { document.getElementById(id).value = v; };
  set("cmp-a1", a1); set("cmp-a2", a2); set("cmp-b1", b1); set("cmp-b2", b2);
  ["cmp-a1", "cmp-a2", "cmp-b1", "cmp-b2"].forEach(function (id) {
    document.getElementById(id).addEventListener("change", cmpRender);
  });
  cmpRender();
}

'''
h = h[:start] + js + h[end:]
open(P, 'w', encoding='utf-8').write(h)
print('ok', len(h), 'runs removed', 'DATA.runs' not in h)
