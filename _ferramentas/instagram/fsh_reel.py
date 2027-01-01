#!/usr/bin/env python3
"""Gera um reel vertical (1080x1920, 30 fps, H.264, faixa de áudio silenciosa, exigida por alguns leitores) a partir de um JSON.

Uso: python3 fsh_reel.py post.json --out /tmp/out
Lê a chave "reel" do JSON:
  {"cenas": [{"fundo": "tinta"|"papel"|"tijolo", "grande": "1", "titulo": "...", "texto": "...",
              "dur": 2.5, "texto_em": 0.8}]}
Cada cena é renderizada com as fontes da marca (Newsreader + IBM Plex Mono, via fsh_ig.py),
com zoom lento e corte seco para a cena seguinte. Se a cena tiver "texto", o texto entra
com um corte a "texto_em" segundos (legenda ao ritmo da leitura). Sai <id>-reel.mp4 e
<id>-reel-capa.jpg (primeiro fotograma, para verificação).
Safe zone: o texto fica entre y=300 e y=1500 (a interface do Instagram tapa topo e fundo).
"""
import argparse, json, subprocess, tempfile
from pathlib import Path
import fsh_ig as F

CORES = {'tinta': (F.INK, F.PAPER, F.BRICK_L), 'papel': (F.PAPER, F.INK, F.BRICK), 'tijolo': (F.BRICK, F.PAPER, F.INK)}


def html_cena(fonts, c, mostrar_texto):
    bg, fg, ac = CORES[c.get('fundo', 'tinta')]
    grande = f"<div style='font-family:Newsreader;font-size:300px;line-height:.9;color:{ac}'>{F.e(c['grande'])}</div>" if c.get('grande') else ''
    rot = f"<div style='font-family:Plex;font-size:40px;color:{ac};letter-spacing:.04em'>{F.e(c['rotulo'])}</div>" if c.get('rotulo') else ''
    tit = c.get('titulo', '')
    partes = tit.split('. ', 1)
    if len(partes) == 2 and partes[1].strip():
        tit_h = f"{F.e(partes[0])}. <em style='color:{ac}'>{F.e(partes[1])}</em>"
    else:
        tit_h = F.e(tit)
    tam = c.get('tamanho', 112)
    txt = ''
    if c.get('texto'):
        vis = 'visible' if mostrar_texto else 'hidden'
        txt = f"<div class='fit' style='visibility:{vis};font-family:Newsreader;font-size:{c.get('tamanho_texto', 74)}px;line-height:1.2;color:{fg};opacity:.92'>{F.e(c['texto'])}</div>"
    rod = f"<div style='position:absolute;left:90px;right:90px;top:170px;display:flex;align-items:center;gap:16px;font-family:Newsreader;font-size:40px;font-weight:500;color:{fg}'>{F.STAR.replace(F.BRICK, ac)}Fifth Star Hospitality</div>"
    return f"""<!doctype html><html lang="pt-PT"><head><meta charset="utf-8"><style>{fonts}html,body{{margin:0}}</style></head><body>
<div style="position:relative;width:1080px;height:1920px;background:{bg};overflow:hidden">{rod}
<div id="meio" style="position:absolute;left:90px;right:90px;top:300px;height:1200px;display:flex;flex-direction:column;justify-content:center;gap:48px;color:{fg}">
{rot}{grande}<h1 class='fit' style='margin:0;font-family:Newsreader;font-weight:500;font-size:{tam}px;line-height:1.04;letter-spacing:-0.01em'>{tit_h}</h1>{txt}</div>
</div>{F.FIT_JS}</body></html>"""


def clip(png, dur, destino, z0, z1):
    frames = max(1, round(dur * 30))
    # sobe a resolução antes do zoompan para o zoom não tremer
    vf = (f"scale=2160:3840,zoompan=z='{z0}+({z1}-{z0})*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
          f":d={frames}:s=1080x1920:fps=30,format=yuv420p")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', str(png), '-vf', vf,
                    '-frames:v', str(frames), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                    '-r', '30', str(destino)], check=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('spec'); ap.add_argument('--out', default='out')
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text(encoding='utf-8'))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    fonts = F.garantir_fontes(); pid = spec['id']
    with tempfile.TemporaryDirectory() as td:
        td = Path(td); partes = []; zoom = 1.0
        for i, c in enumerate(spec['reel']['cenas']):
            dur = c['dur']; corte = c.get('texto_em') if c.get('texto') else None
            blocos = [(False, corte), (True, dur - corte)] if corte else [(True, dur)]
            for j, (mostra, d) in enumerate(blocos):
                png = td / f'c{i}-{j}.png'
                F.render(html_cena(fonts, c, mostra), 1080, 1920, png.with_suffix('.jpg'))
                z1 = zoom + 0.012 * d
                mp4 = td / f'c{i}-{j}.mp4'; clip(png.with_suffix('.jpg'), d, mp4, round(zoom, 4), round(z1, 4))
                partes.append(mp4); zoom = z1
                if i == 0 and j == 0:
                    subprocess.run(['cp', str(png.with_suffix('.jpg')), str(out / f'{pid}-reel-capa.jpg')], check=True)
            zoom = 1.0  # cada cena recomeça o zoom (corte seco)
        lista = td / 'l.txt'; lista.write_text(''.join(f"file '{p}'\n" for p in partes))
        dest = out / f'{pid}-reel.mp4'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(lista),
                        '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest', '-c:a', 'aac', '-b:a', '64k',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', '30',
                        '-profile:v', 'high', '-movflags', '+faststart', str(dest)], check=True)
    print(dest)


if __name__ == '__main__':
    main()
