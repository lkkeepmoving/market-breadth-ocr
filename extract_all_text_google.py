#!/usr/bin/env python3
"""
Extract all text from stock chart images using Google Cloud Vision API.

Usage:
    # Extract from single image
    python3 extract_all_text_google.py --image "/path/to/image.png"

    # Extract from all images in a directory
    python3 extract_all_text_google.py --dir "/path/to/results/20251219_230728"

    # Save output to file
    python3 extract_all_text_google.py --image "image.png" --output "results.txt"
"""

import os
import sys
import argparse
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not installed, will use system env vars

try:
    from google.cloud import vision
except ImportError:
    print("ERROR: google-cloud-vision is not installed!")
    print("\nPlease install it with:")
    print("  pip install google-cloud-vision")
    sys.exit(1)


class GoogleVisionOCRExtractor:
    """Extract text from images using Google Cloud Vision API."""

    def __init__(self, use_document_detection: bool = True):
        """Initialize the Google Vision client.

        Uses Application Default Credentials (ADC) by default.
        ADC will automatically find credentials from:
        1. gcloud auth application-default login
        2. GOOGLE_APPLICATION_CREDENTIALS environment variable
        3. Service account on Google Cloud resources

        Args:
            use_document_detection: If True, use document_text_detection for better
                                   phrase grouping (similar to Azure). If False, use
                                   basic text_detection for more granular word detection.
        """
        self.use_document_detection = use_document_detection
        try:
            # Let Google Cloud library handle authentication automatically
            # It will use ADC which picks up credentials from gcloud CLI
            self.client = vision.ImageAnnotatorClient()
        except Exception as e:
            error_msg = str(e)
            if "Could not automatically determine credentials" in error_msg or "default credentials" in error_msg.lower():
                raise ValueError(
                    "Google Cloud credentials not found.\n\n"
                    "Please authenticate using ONE of these methods:\n\n"
                    "Method 1 (Recommended - User Credentials with ADC):\n"
                    "  gcloud auth application-default login\n\n"
                    "Method 2 (Service Account):\n"
                    "  1. Download service account JSON key from Google Cloud Console\n"
                    "  2. Set environment variable:\n"
                    "     export GOOGLE_APPLICATION_CREDENTIALS='/path/to/key.json'\n\n"
                    "For more details, see GOOGLE_VISION_SETUP.md"
                )
            else:
                raise

    def extract_text_from_image(self, image_path: str, verbose: bool = False) -> Dict[str, Any]:
        """
        Extract all text from an image using Google Cloud Vision.

        Args:
            image_path: Path to the image file
            verbose: Print detailed extraction info

        Returns:
            Dictionary containing extracted text and metadata
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        if verbose:
            print(f"\nAnalyzing: {image_path}")

        # Read the image file
        with open(image_path, "rb") as f:
            content = f.read()

        image = vision.Image(content=content)

        extracted_data = {
            "file_path": image_path,
            "file_name": os.path.basename(image_path),
            "full_text": "",
            "text_blocks": [],
            "all_text_lines": [],
            "detection_mode": "document" if self.use_document_detection else "text"
        }

        if self.use_document_detection:
            # Use document_text_detection for better phrase/word grouping
            response = self.client.document_text_detection(image=image)

            if response.error.message:
                raise Exception(f"Google Vision API error: {response.error.message}")

            if not response.full_text_annotation:
                if verbose:
                    print("  No text detected in image")
                return extracted_data

            # Get full text
            extracted_data["full_text"] = response.full_text_annotation.text
            extracted_data["all_text_lines"] = response.full_text_annotation.text.split('\n')

            # Extract words and paragraphs for detailed analysis
            line_num = 1
            for page in response.full_text_annotation.pages:
                for block in page.blocks:
                    for paragraph in block.paragraphs:
                        # Combine words in paragraph to form phrases
                        paragraph_text = ""
                        for word in paragraph.words:
                            word_text = "".join([symbol.text for symbol in word.symbols])
                            paragraph_text += word_text + " "

                        paragraph_text = paragraph_text.strip()
                        if paragraph_text:
                            vertices = [(vertex.x, vertex.y) for vertex in paragraph.bounding_box.vertices]
                            block_data = {
                                "text": paragraph_text,
                                "bounding_box": vertices,
                                "confidence": paragraph.confidence if hasattr(paragraph, 'confidence') else None,
                                "type": "paragraph"
                            }
                            extracted_data["text_blocks"].append(block_data)

                            if verbose and line_num <= 50:
                                print(f"  [{line_num}] {paragraph_text}")
                                line_num += 1

            if verbose and len(extracted_data["text_blocks"]) > 50:
                print(f"  ... and {len(extracted_data['text_blocks']) - 50} more text blocks")

        else:
            # Use basic text_detection for granular word-level detection
            response = self.client.text_detection(image=image)

            if response.error.message:
                raise Exception(f"Google Vision API error: {response.error.message}")

            texts = response.text_annotations

            if not texts:
                if verbose:
                    print("  No text detected in image")
                return extracted_data

            # First annotation contains the entire detected text
            if texts:
                extracted_data["full_text"] = texts[0].description
                extracted_data["all_text_lines"] = texts[0].description.split('\n')

            # Individual text blocks with positions
            for i, text in enumerate(texts[1:], 1):  # Skip first (full text)
                vertices = [(vertex.x, vertex.y) for vertex in text.bounding_poly.vertices]

                block_data = {
                    "text": text.description,
                    "bounding_box": vertices,
                    "confidence": None,
                    "type": "word"
                }

                extracted_data["text_blocks"].append(block_data)

                if verbose and i <= 50:  # Limit verbose output
                    print(f"  [{i}] {text.description}")

            if verbose and len(texts) > 51:
                print(f"  ... and {len(texts) - 51} more text blocks")

        return extracted_data

    def extract_from_directory(self, directory: str, pattern: str = "*.png",
                               verbose: bool = False) -> List[Dict[str, Any]]:
        """
        Extract text from all images in a directory.

        Args:
            directory: Directory containing images
            pattern: File pattern to match (default: *.png)
            verbose: Print detailed extraction info

        Returns:
            List of extraction results
        """
        dir_path = Path(directory)
        if not dir_path.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

        image_files = list(dir_path.glob(pattern))
        if not image_files:
            print(f"No images found matching pattern '{pattern}' in {directory}")
            return []

        print(f"Found {len(image_files)} images to process\n")

        results = []
        for i, image_path in enumerate(image_files, 1):
            print(f"[{i}/{len(image_files)}] Processing: {image_path.name}")
            try:
                result = self.extract_text_from_image(str(image_path), verbose=verbose)
                results.append(result)
            except Exception as e:
                print(f"  ERROR: {e}")
                results.append({
                    "file_path": str(image_path),
                    "file_name": image_path.name,
                    "error": str(e)
                })

        return results


def print_extraction_results(results: Dict[str, Any], show_positions: bool = False):
    """Print formatted extraction results."""
    print("\n" + "="*80)
    print(f"EXTRACTION RESULTS: {results['file_name']}")
    print("="*80)

    if 'error' in results:
        print(f"ERROR: {results['error']}")
        return

    print(f"\nTotal lines extracted: {len(results['all_text_lines'])}")
    print(f"Total text blocks: {len(results['text_blocks'])}")

    print("\n" + "-"*80)
    print("ALL EXTRACTED TEXT:")
    print("-"*80)

    for i, line in enumerate(results['all_text_lines'], 1):
        if line.strip():  # Only print non-empty lines
            print(f"{i:3d}. {line}")

    if show_positions:
        print("\n" + "-"*80)
        print("TEXT BLOCKS WITH POSITIONS:")
        print("-"*80)
        for i, block in enumerate(results['text_blocks'][:50], 1):  # Limit to 50 for readability
            print(f"\n{i}. Text: {block['text']}")
            print(f"   Position: {block['bounding_box']}")

        if len(results['text_blocks']) > 50:
            print(f"\n... and {len(results['text_blocks']) - 50} more blocks")


def save_results_to_file(results: Any, output_path: str, format_type: str = "txt"):
    """
    Save extraction results to file.

    Args:
        results: Extraction results (dict or list of dicts)
        output_path: Output file path
        format_type: Output format ('txt' or 'json')
    """
    output_file = Path(output_path)

    if format_type == "json":
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"\nResults saved to: {output_file} (JSON)")

    else:  # txt format
        with open(output_file, 'w', encoding='utf-8') as f:
            if isinstance(results, list):
                # Multiple files
                for i, result in enumerate(results, 1):
                    if 'error' in result:
                        f.write(f"\n{'='*80}\n")
                        f.write(f"FILE {i}: {result['file_name']} [ERROR]\n")
                        f.write(f"{'='*80}\n")
                        f.write(f"Error: {result['error']}\n")
                    else:
                        f.write(f"\n{'='*80}\n")
                        f.write(f"FILE {i}: {result['file_name']}\n")
                        f.write(f"{'='*80}\n")
                        f.write(result['full_text'])
                        f.write("\n")
            else:
                # Single file
                f.write(f"{'='*80}\n")
                f.write(f"FILE: {results['file_name']}\n")
                f.write(f"{'='*80}\n")
                f.write(results['full_text'])

        print(f"\nResults saved to: {output_file} (TXT)")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description="Extract all text from stock chart images using Google Cloud Vision API"
    )

    # Input options
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--image",
        help="Path to a single image file"
    )
    input_group.add_argument(
        "--dir",
        help="Path to directory containing images"
    )

    # Optional arguments
    parser.add_argument(
        "--pattern",
        default="*.png",
        help="File pattern for directory mode (default: *.png)"
    )
    parser.add_argument(
        "--output",
        help="Output file path (optional)"
    )
    parser.add_argument(
        "--format",
        choices=["txt", "json"],
        default="txt",
        help="Output format (default: txt)"
    )
    parser.add_argument(
        "--show-positions",
        action="store_true",
        help="Show bounding box positions in output"
    )
    parser.add_argument(
        "--mode",
        choices=["document", "text"],
        default="document",
        help="Detection mode: 'document' for phrase grouping (default, similar to Azure), "
             "'text' for word-level detection"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output"
    )

    args = parser.parse_args()

    # Initialize extractor
    try:
        use_document = (args.mode == "document")
        extractor = GoogleVisionOCRExtractor(use_document_detection=use_document)

        if args.verbose:
            mode_name = "Document Text Detection (phrase grouping)" if use_document else "Text Detection (word-level)"
            print(f"Using mode: {mode_name}")

    except (ValueError, FileNotFoundError, Exception) as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    try:
        if args.image:
            # Process single image
            results = extractor.extract_text_from_image(args.image, verbose=args.verbose)

            if not args.output:
                print_extraction_results(results, show_positions=args.show_positions)
            else:
                save_results_to_file(results, args.output, args.format)

        else:
            # Process directory
            results = extractor.extract_from_directory(
                args.dir,
                pattern=args.pattern,
                verbose=args.verbose
            )

            if not args.output:
                # Print all results
                for result in results:
                    if 'error' not in result:
                        print_extraction_results(result, show_positions=args.show_positions)
                    else:
                        print(f"\nERROR processing {result['file_name']}: {result['error']}")
            else:
                save_results_to_file(results, args.output, args.format)

    except Exception as e:
        print(f"\nERROR: {type(e).__name__}: {e}")
        print("\nPlease verify:")
        print("1. Your Google Cloud credentials are correct")
        print("2. The Cloud Vision API is enabled in your project")
        print("3. Your service account has the necessary permissions")
        print("4. The image file(s) exist and are readable")
        sys.exit(1)


if __name__ == "__main__":
    main()
