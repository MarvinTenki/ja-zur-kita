from rembg import remove, new_session
from PIL import Image
import argparse

def remove_bg(input_path, output_path):
    print(f"Processing {input_path}...")
    session = new_session('u2netp') # use a much smaller model
    with open(input_path, 'rb') as i:
        with open(output_path, 'wb') as o:
            input_data = i.read()
            output_data = remove(input_data, session=session)
            o.write(output_data)

def main():
    parser = argparse.ArgumentParser(description='Remove backgrounds')
    parser.add_argument('--input', type=str, required=True, help='Path to input image')
    parser.add_argument('--output', type=str, required=True, help='Path to output image')
    args = parser.parse_args()

    remove_bg(args.input, args.output)
    print("Done")

if __name__ == "__main__":
    main()
