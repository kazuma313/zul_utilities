"""
Menjalankan perintah zul dengan `python -m zul`.

Gunanya:
    Cara lain menjalankan perintah `zul`, untuk program yang lebih mudah
    diberi path Python daripada nama perintah. Perantara ACP memakainya
    untuk menjalankan `zul acp tools` dengan Python yang sama.

Cara pakai:
    python -m zul acp tools kode
"""

from zul.cli import app

if __name__ == "__main__":
    app(prog_name="zul")
