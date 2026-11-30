"""Git 저장소의 커밋 기록으로 통계 보고서(git-audit-report.html)를 만들고 브라우저로 엽니다.

사용법: 저장소 루트 폴더에서  python audit.py
필요한 것: Python 3, Git (다른 라이브러리는 필요 없음)
"""
import datetime
import html
import os
import subprocess
import sys
import webbrowser
from collections import Counter

REPORT_NAME = 'git-audit-report.html'
WEEKDAYS = ['월', '화', '수', '목', '금', '토', '일']


def git(*args, cwd):
    result = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, encoding='utf-8')
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout


def find_repo(folder):
    """folder가 속한 Git 저장소의 루트, 못 찾으면 None"""
    try:
        return os.path.normpath(git("rev-parse", "--show-toplevel", cwd=folder).strip())
    except (RuntimeError, FileNotFoundError):
        return None


def read_commits(repo):
    sep = '\x1f'
    out = git('log', '--reverse', '--date=iso-strict', f'--format=%h{sep}%ad{sep}%an{sep}%s', cwd=repo)
    commits = []
    for line in out.splitlines():
        parts = line.split(sep)
        if len(parts) != 4:
            continue
        short_hash, date, author, subject = parts
        commits.append({'hash': short_hash, 'time': datetime.datetime.fromisoformat(date),
                        'author': author, 'subject': subject})
    return commits


def read_line_changes(repo):
    """날짜별 (추가 줄 수, 삭제 줄 수)"""
    out = git('log', '--date=short', '--numstat', '--format=@%ad', cwd=repo)
    changes = {}
    day = None
    for line in out.splitlines():
        if line.startswith('@'):
            day = line[1:]
            changes.setdefault(day, [0, 0])
        elif line.strip() and day:
            added, deleted, _ = line.split('\t', 2)
            if added.isdigit():
                changes[day][0] += int(added)
            if deleted.isdigit():
                changes[day][1] += int(deleted)
    return changes


# ---------------- 보고서 HTML ----------------
STYLE = """
:root { --bg:#f6f7fb; --card:#ffffff; --text:#1d2330; --muted:#667085; --line:#e3e6ee;
        --accent:#2f6fde; --accent2:#9db9ef; --zero:#e9edf5; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#12151c; --card:#1b2029; --text:#e8ebf2; --muted:#98a2b3; --line:#2c3340;
          --accent:#5b93f5; --accent2:#2f4a7a; --zero:#262c37; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text);
       font-family:'Pretendard','Malgun Gothic','Apple SD Gothic Neo',sans-serif; }
main { max-width:1100px; margin:0 auto; padding:32px 16px 48px; }
h1 { margin:0 0 4px; font-size:28px; }
h2 { font-size:18px; margin:0 0 14px; }
.sub { color:var(--muted); margin:0 0 24px; }
.cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:20px; }
.card, section { background:var(--card); border:1px solid var(--line); border-radius:12px; }
.card { padding:16px; }
.card .label { color:var(--muted); font-size:13px; }
.card .value { font-size:26px; font-weight:700; margin-top:6px; font-variant-numeric:tabular-nums; }
.card .note { color:var(--muted); font-size:12px; margin-top:4px; }
.card.key { border-color:var(--accent); }
section { padding:20px; margin-bottom:20px; }
.chart { overflow-x:auto; }
svg text { fill:var(--muted); font-size:11px; }
svg .bar { fill:var(--accent); } svg .bar.zero { fill:var(--zero); }
svg .bar:hover { fill:var(--accent2); }
svg .grid { stroke:var(--line); }
svg .val { fill:var(--text); font-size:11px; font-weight:600; }
svg .cum { fill:none; stroke:var(--accent); stroke-width:2.5; }
table { width:100%; border-collapse:collapse; font-size:14px; }
th, td { text-align:left; padding:7px 8px; border-bottom:1px solid var(--line); }
th { color:var(--muted); font-weight:600; }
td.num { text-align:right; font-variant-numeric:tabular-nums; }
code { font-family:Consolas,monospace; color:var(--muted); }
.two { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
@media (max-width:760px) { .two { grid-template-columns:1fr; } }
.warn { border-left:4px solid #e5a000; }
"""


def page(title, body):
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title><style>{STYLE}</style></head>
<body><main>{body}</main></body></html>"""


def card(label, value, note='', key=False):
    return (f'<div class="card{" key" if key else ""}"><div class="label">{label}</div>'
            f'<div class="value">{value}</div><div class="note">{note}</div></div>')


def daily_chart(days, counts):
    """날짜별 커밋 수 막대 그래프 (커밋이 없는 날도 표시)"""
    bar_w, gap, height, top, bottom, left = 26, 6, 240, 22, 46, 34
    width = left + len(days) * (bar_w + gap) + 10
    peak = max(counts) or 1
    step = max(1, round(peak / 5))
    parts = []
    for v in range(0, peak + 1, step):
        y = top + height - v / peak * height
        parts.append(f'<line class="grid" x1="{left}" x2="{width}" y1="{y:.1f}" y2="{y:.1f}"/>'
                     f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end">{v}</text>')
    for i, (day, n) in enumerate(zip(days, counts)):
        x = left + i * (bar_w + gap)
        h = max(2, n / peak * height)
        y = top + height - h
        cls = 'bar' if n else 'bar zero'
        parts.append(f'<rect class="{cls}" x="{x}" y="{y:.1f}" width="{bar_w}" height="{h:.1f}" rx="3">'
                     f'<title>{day.isoformat()} ({WEEKDAYS[day.weekday()]}) · 커밋 {n}개</title></rect>')
        if n:
            parts.append(f'<text class="val" x="{x + bar_w / 2}" y="{y - 5:.1f}" text-anchor="middle">{n}</text>')
        parts.append(f'<text x="{x + bar_w / 2}" y="{top + height + 16}" text-anchor="middle">'
                     f'{day.month}/{day.day}</text>'
                     f'<text x="{x + bar_w / 2}" y="{top + height + 30}" text-anchor="middle">'
                     f'{WEEKDAYS[day.weekday()]}</text>')
    total_h = top + height + bottom
    return (f'<svg width="{width}" height="{total_h}" viewBox="0 0 {width} {total_h}" role="img" '
            f'aria-label="일별 커밋 수">{"".join(parts)}</svg>')


def cumulative_chart(days, counts):
    """누적 커밋 수 선 그래프"""
    width, height, top, left, bottom = 1000, 180, 16, 40, 26
    total = sum(counts) or 1
    running, points = 0, []
    n = len(days)
    for i, c in enumerate(counts):
        running += c
        x = left + (i / max(1, n - 1)) * (width - left - 10)
        y = top + height - running / total * height
        points.append(f'{x:.1f},{y:.1f}')
    grid = ''.join(f'<line class="grid" x1="{left}" x2="{width}" y1="{top + height - f * height:.1f}" '
                   f'y2="{top + height - f * height:.1f}"/><text x="{left - 6}" '
                   f'y="{top + height - f * height + 4:.1f}" text-anchor="end">{round(total * f)}</text>'
                   for f in (0, 0.25, 0.5, 0.75, 1))
    labels = (f'<text x="{left}" y="{top + height + 18}">{days[0].isoformat()}</text>'
              f'<text x="{width - 10}" y="{top + height + 18}" text-anchor="end">{days[-1].isoformat()}</text>')
    total_h = top + height + bottom
    return (f'<svg width="100%" viewBox="0 0 {width} {total_h}" role="img" aria-label="누적 커밋 수">'
            f'{grid}<polyline class="cum" points="{" ".join(points)}"/>{labels}</svg>')


def build_report(repo, commits):
    name = os.path.basename(repo)
    first, last = commits[0]['time'], commits[-1]['time']
    start_day, end_day = first.date(), last.date()
    period = (end_day - start_day).days + 1
    per_day = Counter(c['time'].date() for c in commits)
    days = [start_day + datetime.timedelta(days=i) for i in range(period)]
    counts = [per_day.get(d, 0) for d in days]
    active = sum(1 for c in counts if c)
    best_day, best_count = max(per_day.items(), key=lambda kv: (kv[1], kv[0]))
    changes = read_line_changes(repo)
    added = sum(a for a, _ in changes.values())
    deleted = sum(d for _, d in changes.values())
    authors = Counter(c['author'] for c in commits)
    weekday = Counter(c['time'].weekday() for c in commits)
    generated = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')

    cards = ''.join([
        card('시작일', start_day.isoformat(), f'첫 커밋 {first.strftime("%H:%M")}', key=True),
        card('개발 기간', f'{period}일', f'{start_day.isoformat()} ~ {end_day.isoformat()}', key=True),
        card('총 커밋', f'{len(commits)}개', f'하루 평균 {len(commits) / period:.1f}개', key=True),
        card('커밋한 날', f'{active}일', f'개발 기간의 {active / period * 100:.0f}%'),
        card('가장 많이 커밋한 날', f'{best_count}개', best_day.isoformat()),
        card('바뀐 줄 수', f'+{added:,}', f'-{deleted:,} 줄 삭제'),
    ])
    author_rows = ''.join(f'<tr><td>{html.escape(a)}</td><td class="num">{n}</td>'
                          f'<td class="num">{n / len(commits) * 100:.0f}%</td></tr>'
                          for a, n in authors.most_common())
    weekday_rows = ''.join(f'<tr><td>{WEEKDAYS[i]}요일</td><td class="num">{weekday.get(i, 0)}</td></tr>'
                           for i in range(7))
    day_rows = ''.join(f'<tr><td>{d.isoformat()} ({WEEKDAYS[d.weekday()]})</td><td class="num">{n}</td>'
                       f'<td class="num">+{changes.get(d.isoformat(), [0, 0])[0]:,}</td>'
                       f'<td class="num">-{changes.get(d.isoformat(), [0, 0])[1]:,}</td></tr>'
                       for d, n in zip(days, counts) if n)
    recent_rows = ''.join(f'<tr><td><code>{c["hash"]}</code></td><td>{c["time"].strftime("%Y-%m-%d %H:%M")}</td>'
                          f'<td>{html.escape(c["subject"])}</td></tr>' for c in reversed(commits[-15:]))
    body = f"""
<h1>{html.escape(name)} Git 통계 보고서</h1>
<p class="sub">저장소 <code>{html.escape(repo)}</code> · 생성 {generated}</p>
<div class="cards">{cards}</div>
<section><h2>일별 커밋 수</h2><div class="chart">{daily_chart(days, counts)}</div></section>
<section><h2>누적 커밋 수</h2>{cumulative_chart(days, counts)}</section>
<div class="two">
<section><h2>작성자별 커밋</h2><table><tr><th>작성자</th><th>커밋</th><th>비율</th></tr>{author_rows}</table></section>
<section><h2>요일별 커밋</h2><table><tr><th>요일</th><th>커밋</th></tr>{weekday_rows}</table></section>
</div>
<section><h2>커밋한 날 상세</h2><table><tr><th>날짜</th><th>커밋</th><th>추가</th><th>삭제</th></tr>{day_rows}</table></section>
<section><h2>최근 커밋 15개</h2><table><tr><th>해시</th><th>시각</th><th>메시지</th></tr>{recent_rows}</table></section>
"""
    return page(f'{name} Git 통계', body)


def build_help(folder, reason):
    body = f"""
<h1>Git 저장소를 찾지 못했습니다</h1>
<section class="warn"><h2>{html.escape(reason)}</h2>
<p>실행한 폴더: <code>{html.escape(folder)}</code></p>
<ol>
<li>audit.py가 프로젝트의 <b>Git 저장소 루트</b>(<code>.git</code> 폴더가 있는 곳)에 있는지 확인하세요.</li>
<li>그 폴더에서 PowerShell을 열고 <code>git status</code>가 오류 없이 나오는지 확인하세요.</li>
<li>Git이 설치되어 있지 않다면 설치한 뒤 PowerShell을 다시 여세요.</li>
<li>저장소에 커밋이 하나 이상 있어야 합니다.</li>
<li>확인한 뒤 다시 <code>python audit.py</code>를 실행하세요.</li>
</ol></section>"""
    return page('Git 저장소 확인', body)


def main():
    folder = os.path.dirname(os.path.abspath(__file__))
    repo = find_repo(folder) or find_repo(os.getcwd())
    commits = []
    if repo:
        try:
            commits = read_commits(repo)
        except RuntimeError:
            commits = []
    if repo and commits:
        report = build_report(repo, commits)
        out_path = os.path.join(repo, REPORT_NAME)
    else:
        reason = '이 폴더는 Git 저장소가 아닙니다.' if not repo else '저장소에 커밋이 없습니다.'
        report = build_help(folder, reason)
        out_path = os.path.join(folder, REPORT_NAME)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f'보고서를 만들었습니다: {out_path}')
    if repo and commits:
        first, last = commits[0]['time'].date(), commits[-1]['time'].date()
        print(f'시작일 {first} · 개발 기간 {(last - first).days + 1}일 · 총 커밋 {len(commits)}개')
    webbrowser.open('file:///' + out_path.replace('\\', '/'))
    return 0 if repo and commits else 1


if __name__ == '__main__':
    sys.exit(main())
