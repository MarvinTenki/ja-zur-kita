.PHONY: all generate cutouts

all: generate

generate:
	@echo "Generating Graphic..."
	venv/bin/python tools/generate_graphic.py --lukas data/assets/lukas_cutout.png --marvin data/assets/marvin_cutout.png --logo data/assets/sozial_ai_logo.png --output linkedin_graphic.png

cutouts:
	@echo "Removing Backgrounds..."
	venv/bin/python tools/remove_backgrounds.py --input data/assets/1786022844861.png --output data/assets/lukas_cutout.png
	venv/bin/python tools/remove_backgrounds.py --input data/assets/marvin-grote-portrait-schwarzer-hintergrund-4320x5400.png --output data/assets/marvin_cutout.png
