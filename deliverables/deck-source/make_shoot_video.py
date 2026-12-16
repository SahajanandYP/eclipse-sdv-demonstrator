"""Animated shoot guide: each scene card plays at 6x speed and shows which view to record, what to do and for how long."""
import numpy as np, imageio
from PIL import Image, ImageDraw, ImageFont
from shots import SCENES, PANELS, fmt, TOTAL

W, H, FPS, SPEED = 1280, 720, 10, 6
F = r'C:\Windows\Fonts'
def font(size, bold=False): return ImageFont.truetype(F + (r'\seguisb.ttf' if bold else r'\segoeui.ttf'), size)
NAVY, TEAL, TEALD, INK, SUB, MUTE, LINE, SOFT, WHITE = '#0E2A33', '#0F8B7A', '#0B5F55', '#14232B', '#52616B', '#8A94A0', '#D7DEE3', '#F4F7F8', '#FFFFFF'
TEALL, AMBL, AMB = '#D5EFE9', '#FAEEDA', '#9A5E0A'
PANEL_COL = {'dash': ('#E6F1FB', '#185FA5'), 'jetson': ('#EAF3DE', '#3B6D11'), 'phone': ('#FAEEDA', '#9A5E0A'), 'pov': ('#FBEAF0', '#993556')}


def wrap(d, text, fnt, width):
    lines, cur = [], ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=fnt) <= width: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines


def rr(d, box, fill, outline=None, r=14, w=2):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=w)


def text_block(d, x, y, text, fnt, color, width, gap=4, maxlines=None):
    lines = wrap(d, text, fnt, width)
    if maxlines: lines = lines[:maxlines]
    for ln in lines:
        d.text((x, y), ln, font=fnt, fill=color); y += fnt.size + gap
    return y


def header(d, kicker, title, right):
    d.rectangle((0, 0, W, 92), fill=NAVY)
    d.text((40, 14), kicker, font=font(15, True), fill='#5DCAA5')
    d.text((40, 38), title, font=font(34, True), fill=WHITE)
    d.text((W - 40 - d.textlength(right, font=font(18)), 34), right, font=font(18), fill='#B9CBD1')


def base_scene(sc, active):
    img = Image.new('RGB', (W, H), SOFT); d = ImageDraw.Draw(img)
    num = sc['id'] if sc['id'] not in ('0', '10', '11') else {'0': 'INTRODUCTION', '10': 'CONCLUSION', '11': 'END'}[sc['id']]
    kicker = sc['title'].split(':')[0].upper() if sc['kind'] == 'usecase' else ('HARDWARE' if sc['kind'] == 'camera' else num)
    header(d, kicker, sc['title'], f'Shoot {fmt(sc["secs"])}   |   preview x{SPEED}')
    # left: views
    d.text((40, 112), 'WHAT TO RECORD, AT THE SAME TIME' if sc['panels'] else 'WHAT TO RECORD', font=font(14, True), fill=TEALD)
    pos = {}
    if sc['panels']:
        for i, (k, label, src) in enumerate(PANELS):
            x, y = 40 + (i % 2) * 290, 140 + (i // 2) * 172
            f, c = PANEL_COL[k]
            rr(d, (x, y, x + 278, y + 160), f, c, 14, 3)
            d.text((x + 16, y + 12), label, font=font(21, True), fill=c)
            d.text((x + 16, y + 40), src, font=font(13), fill=SUB)
            text_block(d, x + 16, y + 64, sc['panels'][k], font(14), INK, 248, 3, 4)
            pos[k] = (x + 252, y + 22)
    else:
        label = 'Camera, close-ups' if sc['kind'] == 'camera' else 'Screen recording + your voice'
        f, c = ('#FBEAF0', '#993556') if sc['kind'] == 'camera' else ('#E6F1FB', '#185FA5')
        rr(d, (40, 140, 568, 484), f, c, 14, 3)
        d.text((60, 154), label, font=font(24, True), fill=c)
        y = 196
        for a in sc['actions']:
            y = text_block(d, 60, y, '- ' + a, font(15), INK, 490, 3) + 6
        pos['cam'] = (540, 164)
    # right: beats
    d.text((620, 112), 'SHOTS AND HOW LONG', font=font(14, True), fill=TEALD)
    y = 140
    n = len(sc['beats'])
    row_h = min(78, int(350 / n))
    for i, (a, b, t) in enumerate(sc['beats']):
        on = i == active
        done = active is not None and i < active
        rr(d, (620, y, 1240, y + row_h - 6), TEAL if on else (WHITE if not done else '#E9EFF1'), TEAL if on else LINE, 10, 2)
        col = WHITE if on else (MUTE if done else INK)
        d.text((634, y + 8), f'{fmt(a)}-{fmt(b)}', font=font(15, True), fill=col)
        d.text((730, y + 8), f'{b - a} s', font=font(15, True), fill=('#D5EFE9' if on else MUTE))
        text_block(d, 800, y + 6, t, font(15), col, 425, 2, 2)
        y += row_h
    # bottom: communication
    rr(d, (40, 508, 1240, 640), WHITE, LINE, 12, 2)
    if sc['comm']:
        d.text((58, 518), 'EXPLAIN THE COMMUNICATION WHILE YOU RECORD', font=font(13, True), fill=TEALD)
        text_block(d, 58, 540, sc['comm'], font(16), INK, 1160, 4, 3)
    else:
        d.text((58, 530), 'Hold the end card for the full time.', font=font(16), fill=SUB)
    return img, pos


def draw_dynamic(img, sc, t_real, frame, pos):
    img = img.copy(); d = ImageDraw.Draw(img)
    # recording dots
    if (frame // 5) % 2 == 0:
        for k, (x, y) in pos.items():
            d.ellipse((x, y, x + 14, y + 14), fill='#D6322B')
    # beat progress bar
    for i, (a, b, t) in enumerate(sc['beats']):
        pass
    # scene progress
    frac = min(1.0, t_real / sc['secs'])
    d.rectangle((40, 664, 1240, 676), fill='#E1E9EC'); d.rectangle((40, 664, 40 + int(1200 * frac), 676), fill=TEAL)
    d.text((40, 681), f'Real time {fmt(int(t_real))} of {fmt(sc["secs"])}', font=font(15), fill=SUB)
    # active beat progress bar
    for i, (a, b, t) in enumerate(sc['beats']):
        if a <= t_real < b:
            n = len(sc['beats']); row_h = min(78, int(350 / n)); y = 140 + i * row_h
            bf = (t_real - a) / (b - a)
            d.rectangle((634, y + row_h - 14, 634 + int(592 * bf), y + row_h - 10), fill='#BFEDE2')
    return img


def card_frames(sc, writer):
    prev_active, base, pos = -2, None, None
    secs = max(6.0, sc['secs'] / SPEED)
    n = int(secs * FPS)
    for f in range(n):
        t_real = min(sc['secs'] - 1e-6, f / n * sc['secs'])
        active = next((i for i, (a, b, _) in enumerate(sc['beats']) if a <= t_real < b), len(sc['beats']) - 1)
        if active != prev_active:
            base, pos = base_scene(sc, active); prev_active = active
        writer.append_data(np.asarray(draw_dynamic(base, sc, t_real, f, pos)))


def title_card(writer):
    img = Image.new('RGB', (W, H), NAVY); d = ImageDraw.Draw(img)
    d.text((80, 80), 'KLE TECH UNIVERSITY  |  INDUSTRY PROJECT', font=font(18, True), fill='#5DCAA5')
    d.text((80, 130), 'How to shoot the demo video', font=font(54, True), fill=WHITE)
    d.text((80, 215), f'Target length {fmt(TOTAL)}  |  this guide plays at x{SPEED}', font=font(22), fill='#B9CBD1')
    for i, (k, label, src) in enumerate(PANELS):
        f, c = PANEL_COL[k]; x = 80 + i * 285
        rr(d, (x, 300, x + 265, 420), f, c, 14, 3)
        d.text((x + 18, 318), label, font=font(26, True), fill=c); d.text((x + 18, 358), src, font=font(16), fill=SUB)
    tips = ['Start all four recordings, then clap once and say "three, two, one, go".', 'Hold every shot still for its full time. Speak slowly. Pause after each action.', 'Use the phone hotspot for the Jetson, the laptop and the phone.']
    y = 470
    for t in tips:
        d.ellipse((80, y + 8, 92, y + 20), fill=TEAL); d.text((108, y), t, font=font(21), fill=WHITE); y += 48
    for f in range(6 * FPS): writer.append_data(np.asarray(img))


def plan_card(writer):
    img = Image.new('RGB', (W, H), SOFT); d = ImageDraw.Draw(img)
    header(d, 'THE PLAN', 'Scenes and how long each takes', f'Total {fmt(TOTAL)}')
    y = 112
    for i, sc in enumerate(SCENES):
        x = 40 if i < 6 else 660
        yy = 112 + (i % 6) * 88
        rr(d, (x, yy, x + 580, yy + 76), WHITE, LINE, 12, 2)
        num = sc['id'] if sc['id'] not in ('0', '10', '11') else {'0': 'Intro', '10': 'End', '11': 'End'}[sc['id']]
        d.text((x + 16, yy + 10), sc['title'], font=font(20, True), fill=INK)
        kind = {'slides': 'slides + voice', 'camera': 'camera close-ups', 'usecase': '4 views at once'}[sc['kind']]
        d.text((x + 16, yy + 42), kind, font=font(15), fill=SUB)
        t = fmt(sc['secs']); d.text((x + 560 - d.textlength(t, font=font(26, True)), yy + 20), t, font=font(26, True), fill=TEAL)
    for f in range(8 * FPS): writer.append_data(np.asarray(img))


def edit_card(writer):
    img = Image.new('RGB', (W, H), NAVY); d = ImageDraw.Draw(img)
    d.text((80, 70), 'Then edit', font=font(50, True), fill=WHITE)
    # 2x2 split diagram
    for i, (k, label, src) in enumerate(PANELS):
        f, c = PANEL_COL[k]; x, y = 80 + (i % 2) * 250, 170 + (i // 2) * 160
        rr(d, (x, y, x + 240, y + 150), f, c, 12, 3); d.text((x + 16, y + 56), label, font=font(24, True), fill=c)
    steps = ['Line up the four views by the clap.', '2 x 2 split screen, same size for every view.', 'Show the block-diagram slide for 5 to 10 s at the start of each use case.', 'Cut the waiting. Add a small "time cut" label.', 'Voice on top. Music off or very quiet.', 'Export MP4, 1080p, 30 fps.']
    y = 170
    for s_ in steps:
        d.ellipse((620, y + 8, 632, y + 20), fill='#5DCAA5'); y = text_block(d, 650, y, s_, font(22), WHITE, 560, 4) + 14
    d.text((80, 640), 'Script, timings and voice-over: KLE_SDV_Video_Script_and_Shot_List.docx', font=font(18), fill='#8FA6AE')
    for f in range(8 * FPS): writer.append_data(np.asarray(img))


if __name__ == '__main__':
    out = 'KLE_SDV_Video_Shoot_Guide.mp4'
    w = imageio.get_writer(out, fps=FPS, codec='libx264', quality=7, macro_block_size=16, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    title_card(w); plan_card(w)
    for sc in SCENES: card_frames(sc, w)
    edit_card(w)
    w.close()
    print('wrote', out)
