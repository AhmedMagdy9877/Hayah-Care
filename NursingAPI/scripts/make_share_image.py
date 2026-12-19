"""Rebuild the social preview from the client-supplied Hayah Care artwork."""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def main():
    with Image.open(ROOT / "assets" / "hayah-care-brand.png") as image:
        if image.size != (1200, 630):
            raise ValueError("The supplied artwork must be 1200 x 630 pixels")
        output = ROOT / "frontend" / "share.png"
        image.save(output, format="PNG", optimize=True)
    print(f"Generated {output}")


if __name__ == "__main__":
    main()
