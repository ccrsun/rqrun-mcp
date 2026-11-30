import json, re

P = '/workspace/rq-dashboard/index.html'
h = open(P, encoding='utf-8').read()
runs = json.load(open('/workspace/.rq-mcp/runs.json', encoding='utf-8'))

# 1) 数据：追加逐次训练跑力
i = h.index('const DATA = ') + len('const DATA = ')
j = h.index(';\n', i)
d = json.loads(h[i:j])
d['runs'] = runs
h = h[:i] + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + h[j:]

# 2) 标签页按钮
old_tab = '<button data-tab="weekly">周度</button>'
assert old_tab in h
h = h.replace(old_tab, old_tab + '\n      <button data-tab="compare">跑力对比</button>', 1)

# 3) 对比面板
k = h.index('id="panel-weekly"')
k = h.index('</section>', k) + len('</section>')
panel = '''
  <section id="panel-compare" hidden>
    <div class="panel">
      <div class="panel-head"><span class="idx">CMP</span><h3>跑力趋势对比</h3>
        <span class="range" id="cmp-range"></span></div>
      <div class="hint">选择两个时段，按区间内训练次序对齐；点为该次训练的即时跑力</div>
      <div class="cmp-bar">
        <div class="cmp-set"><b>A</b><input type="date" id="cmp-a1"><span>→</span>
          <input type="date" id="cmp-a2"><em id="a-info"></em></div>
        <div class="cmp-set"><b>B</b><input type="date" id="cmp-b1"><span>→</span>
          <input type="date" id="cmp-b2"><em id="b-info"></em></div>
      </div>
      <div id="cmp-chart" class="chart"></div>
    </div>
    <div class="grid">
      <div class="panel"><div class="panel-head"><span class="idx">A</span><h3>区间 A 摘要</h3></div>
        <div class="cmp-kpis" id="a-kpis"></div></div>
      <div class="panel"><div class="panel-head"><span class="idx">B</span><h3>区间 B 摘要</h3></div>
        <div class="cmp-kpis" id="b-kpis"></div></div>
    </div>
  </section>'''
h = h[:k] + panel + h[k:]

# 4) 样式
css = '''
.cmp-bar{display:flex;flex-wrap:wrap;gap:12px;margin:4px 0 8px}
.cmp-set{display:flex;align-items:center;gap:8px;padding:8px 10px;border:1px solid var(--line);
  border-radius:10px;background:var(--surface-2)}
.cmp-set>b{width:18px;height:18px;border-radius:6px;display:grid;place-items:center;
  font-size:10px;background:var(--accent);color:var(--accent-ink)}
.cmp-set input[type="date"]{background:transparent;border:none;outline:none;color:var(--text);
  font-family:"IBM Plex Mono",monospace;font-size:12px}
.cmp-set em{font-style:normal;color:var(--faint);font-size:10.5px}
.cmp-kpis{display:grid;grid-template-columns:1fr 1fr;gap:10px;padding:2px 14px 14px}
.cmp-kpi{border:1px solid var(--line-soft);border-radius:10px;padding:9px 11px;background:var(--bg-soft)}
.cmp-kpi span{display:block;font-size:10px;color:var(--faint);margin-bottom:4px}
.cmp-kpi b{font-size:15px;font-family:"IBM Plex Mono",monospace;font-weight:600}
</style>'''
assert '</style>' in h
h = h.replace('</style>', css, 1)

# 5) 逻辑
js = r'''
const RUNS = (DATA.runs || []).filter(function (r) { return r && r.d && r.rl > 0; });

function cmpShift(iso, days) {
  const t = new Date(iso + "T00:00:00");
  t.setDate(t.getDate() + days);
  return t.toISOString().slice(0, 10);
}
function cmpPick(a1, a2) {
  return RUNS.filter(function (r) { return r.d >= a1 && r.d <= a2; });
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
  return cell("训练次数", n + " 次") +
    cell("平均跑力", avg == null ? "-" : avg.toFixed(1)) +
    cell("最高 / 最低", n ? mx.toFixed(1) + " / " + mn.toFixed(1) : "-") +
    cell("首末变化", dl == null ? "-" : (dl > 0 ? "+" : "") + dl.toFixed(1));
}
function cmpRender() {
  const val = function (id) { return document.getElementById(id).value || ""; };
  const a1 = val("cmp-a1"), a2 = val("cmp-a2"), b1 = val("cmp-b1"), b2 = val("cmp-b2");
  if (!a1 || !a2 || !b1 || !b2) return;
  const A = cmpPick(a1, a2), B = cmpPick(b1, b2);
  const P = palette();
  const len = Math.max(A.length, B.length, 1);
  const mk = function (rows) {
    return rows.map(function (r) { return { value: r.rl, d: r.d, km: r.km }; });
  };
  document.getElementById("a-kpis").innerHTML = cmpKpis(A);
  document.getElementById("b-kpis").innerHTML = cmpKpis(B);
  document.getElementById("a-info").textContent = A.length + " 次";
  document.getElementById("b-info").textContent = B.length + " 次";
  document.getElementById("cmp-range").textContent =
    "A " + a1.slice(5) + "→" + a2.slice(5) + " · B " + b1.slice(5) + "→" + b2.slice(5);

  const base = baseText(P);
  const opt = Object.assign(base, {
    color: [P.c[0], P.c[1]],
    tooltip: Object.assign(base.tooltip, {
      trigger: "axis",
      formatter: function (ps) {
        if (!ps.length) return "";
        return ps.map(function (p) {
          const o = p.data || {};
          const v = o.value == null ? "-" : o.value;
          const tail = o.d ? "（" + o.d.slice(5) + " · " + o.km + " km）" : "";
          return p.marker + p.seriesName + "：" + v + tail;
        }).join("<br>");
      }
    }),
    legend: Object.assign(base.legend, { data: ["区间 A", "区间 B"] }),
    grid: { top: 34, left: 46, right: 20, bottom: 34 },
    xAxis: {
      type: "category", boundaryGap: false,
      data: Array.from({ length: len }, function (_, i) { return "#" + (i + 1); }),
      axisTick: { show: false }, axisLine: { lineStyle: { color: P.grid } },
      axisLabel: { fontSize: 10.5, color: P.text }
    },
    yAxis: {
      type: "value", scale: true, name: "即时跑力",
      nameTextStyle: { fontSize: 10, color: P.muted },
      axisLabel: { fontSize: 10.5, color: P.text },
      splitLine: { lineStyle: { color: P.grid } }
    },
    series: [
      { name: "区间 A", type: "line", data: mk(A), connectNulls: true,
        symbolSize: 6, lineStyle: { width: 2 } },
      { name: "区间 B", type: "line", data: mk(B), connectNulls: true,
        symbolSize: 6, lineStyle: { width: 2, type: "dashed" } }
    ]
  });
  getChart("cmp-chart").setOption(opt, true);
}
function cmpInit() {
  if (!RUNS.length) return;
  const last = RUNS[RUNS.length - 1].d;
  const a2 = last, a1 = cmpShift(a2, -89);
  const b2 = cmpShift(a1, -1), b1 = cmpShift(b2, -89);
  const set = function (id, v) { document.getElementById(id).value = v; };
  set("cmp-a1", a1); set("cmp-a2", a2); set("cmp-b1", b1); set("cmp-b2", b2);
  ["cmp-a1", "cmp-a2", "cmp-b1", "cmp-b2"].forEach(function (id) {
    document.getElementById(id).addEventListener("change", cmpRender);
  });
  cmpRender();
}

'''
anchor = 'document.querySelectorAll(".tabs button").forEach(function (btn) {'
assert anchor in h
h = h.replace(anchor, js + anchor, 1)

h = h.replace('["monthly", "weekly"].forEach(function (name) {',
              '["monthly", "weekly", "compare"].forEach(function (name) {', 1)
h = h.replace('renderYear(currentYear);\n</script>',
              'renderYear(currentYear);\ncmpInit();\n</script>', 1)

open(P, 'w', encoding='utf-8').write(h)
print('ok', len(h))
