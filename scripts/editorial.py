"""Inline illustrations for the public site. All paths render without scripts."""
from datetime import date
from math import sin, pi


def ribbon():
    """A family of folded curves, independent of market data."""
    layers = []
    for layer in range(4):
        strokes = []
        for i in range(layer * 16, (layer + 1) * 16):
            u = i / 63
            w = sin(u * pi)
            def point(x, y):
                return f'{x:.1f} {y:.1f}'
            a = point(8 + 106*u, 258 + 84*u)
            b = point(121 + 64*u, 253 + 123*u - 20*w)
            c = point(126 + 162*u, 28 + 122*u + 34*w)
            d = point(268 + 128*u, 131 + 103*u + 30*w)
            e = point(410 + 94*u, 234 + 84*u + 26*w)
            f = point(456 + 124*u, 339 - 60*u + 75*w)
            g = point(642 - 21*u, 39 + 158*u)
            strokes.append(f'<path d="M{a}C{b} {c} {d}C{e} {f} {g}"/>')
        layers.append(f'<g class="fold fold-{layer}">' + ''.join(strokes) + '</g>')
    return ('<div class="signature" aria-hidden="true"><svg viewBox="0 0 650 375" fill="none" focusable="false">'
            '<g class="register" stroke-width=".9"><path d="M4 32h12M10 26v12M628 340h12M634 334v12"/></g>'
            '<g class="folds" stroke="currentColor" stroke-width="1.3">' + ''.join(layers) +
            '</g></svg></div>')


def sparkline(points, as_of, lang):
    """Use the same observations and gap flags as the full market chart."""
    as_of = str(as_of)[:10]
    samples = [item for item in points if item['date'] <= as_of][-60:]
    if len(samples) < 2 or samples[-1]['date'] != as_of:
        return ''
    days = [date.fromisoformat(item['date']).toordinal() for item in samples]
    duration = max(1, days[-1] - days[0])
    line = []
    for i, p in enumerate(samples):
        x = 4 + (days[i]-days[0]) / duration * 242
        y = 58 - p['score'] * .54
        cmd = 'M' if not i or p.get('breakBefore') else 'L'
        line.append(f'{cmd}{x:.2f},{y:.2f}')
    title = ('风险评分走势' if lang == 'zh' else 'Risk score') + f" · {samples[0]['date']} – {samples[-1]['date']}"
    return (f'<svg class="market-mini" role="img" aria-label="{title}" viewBox="0 0 250 62" fill="none">'
            f'<title>{title}</title><path stroke="var(--grid)" stroke-dasharray="2 4" d="M4 31H246"/>'
            f'<path stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" d="{" ".join(line)}"/>'
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.4" fill="currentColor"/></svg>')


def view_switch(lang):
    labels = ['网格视图', '列表视图'] if lang == 'zh' else ['Grid view', 'List view']
    icons = ['<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
             '<path d="M3 5h3m3 0h12M3 12h3m3 0h12M3 19h3m3 0h12"/>']
    buttons = ''.join(f'<button type="button" data-layout="{layout}" aria-label="{label}" title="{label}" aria-pressed="{str(i==0).lower()}"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">{icons[i]}</svg></button>'
                      for i, (layout, label) in enumerate(zip(('grid', 'list'), labels)))
    return '<div class="view-switch" hidden>' + buttons + '</div>'


def artwork(variant, date_key, slug):
    """Deterministic print studies. No numbers in the artwork represent securities."""
    if variant == 'weekly' and date_key:
        issue = date.fromisoformat(date_key[:10]).isocalendar().week
        design = (3 - issue) % 6
    elif variant == 'personal':
        issue = sum(map(ord, slug))
        design = {'what-margin-debt-tells-us': 4, 'sp500-ai-wave-2026': 1,
                  'when-winners-stop-winning': 5, 'winners-glide-losers-stumble': 2}.get(slug, 4)
    else:
        return '', ''
    if design in (0, 4):
        return ('mountain' if design == 0 else 'topography'), ''
    shift = 10 * (issue % 5 - 2)
    if design == 1:
        # Nested arcs, cropped to the edges like a two-ink poster.
        paper, ink = '#103636', '#bfd7c7'
        strokes = ''.join(f'<circle cx="{180 + shift + i * 3}" cy="270" r="{88 + i * 6.3:.1f}"/>' for i in range(44))
    elif design == 2:
        paper, ink = '#e2e6dc', '#24584f'
        strokes = ''.join(f'<path d="M{i*10-40} 310L{130+i*7} {114+shift-i*3}l260 105"/>' for i in range(59))
    elif design == 3:
        paper, ink = '#5c8278', '#f0f0e4'
        strokes = ''.join(f'<ellipse cx="{275+shift}" cy="145" rx="{62+4*i}" ry="{62+i*2.9:.1f}" transform="rotate({i*1.55:.1f} {275+shift} 145)"/>' for i in range(52))
    else:
        paper, ink = '#d2dbd0', '#163c3d'
        strokes = ''.join(f'<path d="M-20 {280-4*i}C140 {300-4*i} 266 {214-6*i} 324 {154-3*i}S460 {30+2*i+shift} 640 {-30+4*i}"/>' for i in range(43))
    return '', (f'<svg viewBox="0 0 600 250" preserveAspectRatio="xMidYMid slice" focusable="false">'
                f'<path fill="{paper}" d="M0 0H600V250H0Z"/><g fill="none" stroke="{ink}" stroke-width="2.05">{strokes}</g></svg>')
