from PIL import Image, ImageDraw, ImageFont
import os
import argparse

def main():
    parser = argparse.ArgumentParser(description='Generate LinkedIn Graphic')
    parser.add_argument('--lukas', type=str, required=True, help='Path to Lukas cutout image')
    parser.add_argument('--marvin', type=str, required=True, help='Path to Marvin cutout image')
    parser.add_argument('--logo', type=str, required=True, help='Path to Sozial AI logo image')
    parser.add_argument('--output', type=str, default='linkedin_graphic.png', help='Output path')
    args = parser.parse_args()

    # Create canvas (vertical format, e.g., 1080x1350 for LinkedIn)
    WIDTH, HEIGHT = 1080, 1350
    bg_color = (250, 250, 252) # Off-White
    accent_color = (255, 120, 0) # Orange
    text_color = (40, 40, 40)
    gray_color = (100, 100, 100)

    canvas = Image.new('RGB', (WIDTH, HEIGHT), color=bg_color)
    draw = ImageDraw.Draw(canvas)

    # Load images
    marvin_img = Image.open(args.marvin).convert("RGBA")
    lukas_img = Image.open(args.lukas).convert("RGBA")
    logo_img = Image.open(args.logo).convert("RGBA")

    # Resize images
    marvin_height = 800
    marvin_aspect = marvin_img.width / marvin_img.height
    marvin_resized = marvin_img.resize((int(marvin_height * marvin_aspect), marvin_height), Image.Resampling.LANCZOS)

    lukas_height = 800
    lukas_aspect = lukas_img.width / lukas_img.height
    lukas_resized = lukas_img.resize((int(lukas_height * lukas_aspect), lukas_height), Image.Resampling.LANCZOS)

    # Paste people
    lukas_x = -50
    lukas_y = HEIGHT - lukas_height
    canvas.paste(lukas_resized, (lukas_x, lukas_y), lukas_resized)

    marvin_x = WIDTH - marvin_resized.width + 50
    marvin_y = HEIGHT - marvin_height
    canvas.paste(marvin_resized, (marvin_x, marvin_y), marvin_resized)

    # Draw geometric accents
    draw.polygon([(0, 0), (WIDTH, 0), (WIDTH, 350), (0, 150)], fill=(255, 255, 255))
    draw.rectangle([(100, 250), (115, 310)], fill=accent_color)
    draw.rectangle([(WIDTH-200, 80), (WIDTH-180, 100)], fill=accent_color)
    draw.ellipse([(150, 40), (190, 80)], outline=accent_color, width=4)
    draw.ellipse([(WIDTH-100, 250), (WIDTH-30, 320)], outline=accent_color, width=5)

    # Try to load a font, fallback to default
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 65)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 45)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_tiny = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except IOError:
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()
        font_tiny = ImageFont.load_default()

    # Title and Phases
    title = "KI IM UNTERNEHMEN\nERFOLGREICH INTEGRIEREN"
    draw.text((100, 90), title, fill=text_color, font=font_large)

    phases = [
        ("Phase 1:", "Kennenlernen & Potenzialanalyse"),
        ("Phase 2:", "Strategie & Roadmap"),
        ("Phase 3:", "Schulung & KI-Workshops"),
        ("Phase 4:", "Pilotprojekt & Begleitung")
    ]

    start_y = 350
    for i, (p_title, p_desc) in enumerate(phases):
        draw.ellipse([(90, start_y + i*100 + 10), (115, start_y + i*100 + 35)], fill=accent_color)
        draw.text((135, start_y + i*100), p_title, fill=accent_color, font=font_medium)
        draw.text((360, start_y + i*100 + 13), p_desc, fill=text_color, font=font_small)

    # Branding / Name Tags
    lukas_tag_x = 40
    lukas_tag_y = HEIGHT - 200
    draw.rounded_rectangle([(lukas_tag_x, lukas_tag_y), (lukas_tag_x + 400, lukas_tag_y + 130)], radius=20, fill=(255,255,255), outline=accent_color, width=3)
    draw.text((lukas_tag_x + 25, lukas_tag_y + 20), "Lukas", fill=text_color, font=font_medium)
    draw.text((lukas_tag_x + 25, lukas_tag_y + 80), "Geschäftsführer Sozial AI", fill=gray_color, font=font_tiny)

    # Add Logo for Lukas
    logo_width = 120
    logo_aspect = logo_img.width / logo_img.height
    logo_resized = logo_img.resize((logo_width, int(logo_width / logo_aspect)), Image.Resampling.LANCZOS)
    canvas.paste(logo_resized, (lukas_tag_x + 240, lukas_tag_y + 40), logo_resized)

    # Marvin Tag
    marvin_tag_w = 460
    marvin_tag_x = WIDTH - marvin_tag_w - 40
    marvin_tag_y = HEIGHT - 220
    draw.rounded_rectangle([(marvin_tag_x, marvin_tag_y), (marvin_tag_x + marvin_tag_w, marvin_tag_y + 130)], radius=20, fill=(255,255,255), outline=accent_color, width=3)
    draw.text((marvin_tag_x + 25, marvin_tag_y + 20), "Marvin", fill=text_color, font=font_medium)
    draw.text((marvin_tag_x + 25, marvin_tag_y + 75), "KI Trainer, Berater und Speaker", fill=gray_color, font=font_tiny)

    # Save
    canvas.save(args.output)
    print(f"Graphic generated at {args.output}")

if __name__ == "__main__":
    main()
