#VERSION: 4
#DATE: 2026-11-04
import st7789
from memory import access_setting

CUSTOM_DEFAULT = {
    'day':   {'background': (248, 0, 248), 'accent': (128, 0, 128), 'label': (0, 0, 0)},
    'night': {'background': (8, 0, 8),     'accent': (24, 0, 24),   'label': (248, 128, 248)},
    'backlight': (180, 0, 255),
}

def get_custom_theme():
    saved = access_setting('custom_theme') or {}
    result = {
        'day': {k: list(v) for k, v in CUSTOM_DEFAULT['day'].items()},
        'night': {k: list(v) for k, v in CUSTOM_DEFAULT['night'].items()},
        'backlight': list(CUSTOM_DEFAULT['backlight']),
    }
    for variant in ('day', 'night'):
        for slot, value in (saved.get(variant) or {}).items():
            if slot in result[variant] and isinstance(value, (list, tuple)) and len(value) == 3:
                result[variant][slot] = list(value)
    bl = saved.get('backlight')
    if isinstance(bl, (list, tuple)) and len(bl) == 3:
        result['backlight'] = list(bl)
    return result

class ColorProfile:
    def __init__(self, theme, backlight=False):
        self.theme = theme
        self.backlight = bool(backlight)
        self.colors = {}
        self._load_theme()


    def _load_theme(self):
        """Load color variants for selected theme and backlight."""
        themes = {
            'OEM': {
                'backlight': (255, 52, 0),
                False: {
                    'background': (255, 165, 0),
                    'foreground': (255, 255, 255),
                    'accent':     (245, 155, 25),
                    'highlight':  (255, 255, 255),
                    'label':      (0, 0, 0),
                },
                True: {
                    'background': (1, 6, 14),
                    'foreground': (255, 255, 255),
                    'accent':     (4, 10, 30),
                    'highlight':  (120, 120, 120),
                    'label':      (255, 165, 0),
                },
            },
            'Nardone': {
                'backlight': (255, 45, 1),
                False: {
                    'background': (255, 192, 32),
                    'foreground': (255, 255, 255),
                    'accent':     (255, 165, 30),
                    'highlight':  (255, 255, 255),
                    'label':      (0, 0, 0),
                },
                True: {
                    'background': (1, 6, 5),
                    'foreground': (255, 255, 255),
                    'accent':     (4, 10, 30),
                    'highlight':  (120, 120, 120),
                    'label':      (255, 192, 32),
                },
            },
            'Sport': {
                'backlight': (255, 0, 0),
                False: {
                    'background': (255, 14, 0),
                    'foreground': (255, 255, 255),
                    'accent':     (50, 4, 4),
                    'highlight':  (255, 255, 255),
                    'label':      (255, 250, 240),
                },
                True: {
                    'background': (16, 0, 0),
                    'foreground': (255, 255, 255),
                    'accent':     (40, 40, 40),
                    'highlight':  (160, 160, 160),
                    'label':      (248, 64, 64),
                },
            },
            'Turbo': {
                'backlight': (0, 255, 15),
                False: {
                    'background': (0, 252, 0),
                    'foreground': (0, 0, 0),
                    'accent':     (0, 200, 0),
                    'highlight':  (255, 255, 255),
                    'label':      (0, 0, 0),
                },
                True: {
                    'background': (0, 16, 0),
                    'foreground': (255, 255, 255),
                    'accent':     (0, 32, 0),
                    'highlight':  (160, 160, 160),
                    'label':      (0, 252, 0),
                },
            },
            'Arcade': {
                'backlight': (20, 255, 40),
                False: {
                    'background': (4, 57, 12),
                    'foreground': (255, 255, 255),
                    'accent':     (3, 42, 6),
                    'highlight':  (255, 255, 255),
                    'label':      (240, 190, 160),
                },
                True: {
                    'background': (4, 6, 4),
                    'foreground': (255, 255, 255),
                    'accent':     (20, 20, 20),
                    'highlight':  (160, 160, 160),
                    'label':      (20, 255, 40),
                },
            },
        }

        if self.theme == 'Custom':
            custom = get_custom_theme()
            variant_key = 'night' if self.backlight else 'day'
            base = custom[variant_key]
            variant = {
                'background': tuple(base['background']),
                'accent':     tuple(base['accent']),
                'label':      tuple(base['label']),
                'foreground': (255, 255, 255),
                'highlight':  (160, 160, 160) if self.backlight else (255, 255, 255),
            }
            backlight_rgb = tuple(custom['backlight'])
        else:
            theme = self.theme
            if theme == 'OEM' and access_setting('Nardone'):
                theme = 'Nardone'
            variant = themes.get(theme, themes['OEM'])[self.backlight]
            backlight_rgb = themes.get(theme, themes['OEM'])['backlight']

        self.rgb = dict(variant)
        self.rgb['backlight'] = backlight_rgb

        self.colors = {name: st7789.color565(*rgb) for name, rgb in variant.items()}
        self.colors['backlight'] = backlight_rgb

    def get_rgb(self, name):
        return self.rgb.get(name, (255, 0, 255))

    def set_theme(self, theme):
        self.theme = theme
        self._load_theme()

    def set_backlight(self, state):
        self.backlight = bool(state)
        self._load_theme()

    def set_color(self, name, rgb):
        self.rgb[name] = tuple(rgb)
        self.colors[name] = st7789.color565(*rgb)

    def get(self, name):
        return self.colors.get(name, st7789.color565(255, 0, 255))  # fallback magenta