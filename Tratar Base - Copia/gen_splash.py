"""Gera splash.png para o build PyInstaller. Roda sob demanda pelo build.bat."""
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("[gen_splash] Pillow nao instalado. Pulando geracao de splash.")
    print("[gen_splash] Para instalar:  pip install Pillow")
    sys.exit(0)

# Mesma paleta do app
W, H = 440, 200
BG     = (11, 12, 14)       # C_BG
SURF   = (22, 23, 26)       # C_SURFACE
ACCENT = (6, 182, 212)      # C_ACCENT (ciano)
TEXT   = (244, 244, 245)    # C_TEXT
MUTED  = (113, 113, 122)    # C_MUTED
BORDER = (38, 39, 43)       # C_BORDER

img = Image.new('RGB', (W, H), BG)
d = ImageDraw.Draw(img)

# Borda sutil
d.rectangle([(0, 0), (W - 1, H - 1)], outline=BORDER, width=1)

# Losango ciano (igual ao header da app)
cx, cy = 38, 70
size = 11
d.polygon([
    (cx, cy - size), (cx + size, cy),
    (cx, cy + size), (cx - size, cy),
], fill=ACCENT)

# Tenta usar Segoe UI (Windows). Cai para default se não achar.
def _font(name, size):
    for path in (name, f"C:/Windows/Fonts/{name}"):
        try:
            return ImageFont.truetype(path, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()

f_title = _font("segoeuib.ttf", 22)   # Segoe UI Bold
f_sub   = _font("segoeui.ttf", 10)    # Segoe UI
f_load  = _font("segoeui.ttf", 9)

# Título e subtítulo
d.text((62, 56),  "Limpador de Planilhas", fill=TEXT,  font=f_title)
d.text((62, 90),  "Cabeçalho automático · Caracteres especiais · CPF",
       fill=MUTED, font=f_sub)

# Linha divisória sutil
d.line([(20, 130), (W - 20, 130)], fill=BORDER, width=1)

# Espaço de "Carregando..." (texto vem do PyInstaller, posicionado pelo spec em y=150)
# Não desenhamos nada aqui — o text_default do spec sobrescreve.

img.save('splash.png', optimize=True)
print(f"[gen_splash] splash.png gerado ({W}x{H})")
