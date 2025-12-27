#!/usr/bin/env python3
"""
Extract all text from stock chart images using Azure Document Intelligence.

Usage:
    # Extract from single image
    python3 extract_all_text.py --image "/path/to/image.png"

    # Extract from all images in a directory
    python3 extract_all_text.py --dir "/path/to/results/20251219_230728"

    # Save output to file
    python3 extract_all_text.py --image "image.png" --output "results.txt"
"""

import os
import sys
import argparse
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from azure.ai.formrecognizer import DocumentAnalysisClient
from azure.core.credentials import AzureKeyCredential

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not installed, will use system env vars


class AzureOCRExtractor:
    """Extract text from images using Azure Document Intelligence."""

    def __init__(self, endpoint: str, api_key: str):
        """
        Initialize the Azure OCR client.

        Args:
            endpoint: Azure Document Intelligence endpoint URL
            api_key: Azure Document Intelligence API key
        """
        self.client = DocumentAnalysisClient(
            endpoint=endpoint,
            credential=AzureKeyCredential(api_key)
        )

    def extract_text_from_image(self, image_path: str, verbose: bool = False) -> Dict[str, Any]:
        """
        Extract all text from an image using Azure Document Intelligence.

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

        # Read and analyze the image
        with open(image_path, "rb") as f:
            poller = self.client.begin_analyze_document(
                model_id="prebuilt-read",
                document=f
            )

        result = poller.result()

        # Extract all text with positions
        extracted_data = {
            "file_path": image_path,
            "file_name": os.path.basename(image_path),
            "pages": [],
            "all_text_lines": [],
            "all_text_combined": ""
        }

        for page_num, page in enumerate(result.pages, 1):
            page_data = {
                "page_number": page_num,
                "width": page.width,
                "height": page.height,
                "lines": []
            }

            for line in page.lines:
                line_data = {
                    "text": line.content,
                    "confidence": getattr(line, 'confidence', None),
                    "bounding_box": None
                }

                # Extract bounding box if available
                if hasattr(line, 'polygon') and line.polygon:
                    line_data["bounding_box"] = [
                        {"x": point.x, "y": point.y} for point in line.polygon
                    ]

                page_data["lines"].append(line_data)
                extracted_data["all_text_lines"].append(line.content)

                if verbose:
                    print(f"  [{page_num}] {line.content}")

            extracted_data["pages"].append(page_data)

        # Combine all text
        extracted_data["all_text_combined"] = "\n".join(extracted_data["all_text_lines"])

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

    print(f"\nTotal lines extracted: {len(results['all_text_lines'])}")
    print(f"Total pages: {len(results['pages'])}")

    print("\n" + "-"*80)
    print("ALL EXTRACTED TEXT:")
    print("-"*80)

    for i, line in enumerate(results['all_text_lines'], 1):
        print(f"{i:3d}. {line}")

    if show_positions:
        print("\n" + "-"*80)
        print("TEXT WITH POSITIONS:")
        print("-"*80)
        for page in results['pages']:
            print(f"\nPage {page['page_number']} (Size: {page['width']}x{page['height']})")
            for line_data in page['lines']:
                print(f"  Text: {line_data['text']}")
                if line_data['confidence']:
                    print(f"    Confidence: {line_data['confidence']:.4f}")
                if line_data['bounding_box']:
                    print(f"    Position: {line_data['bounding_box']}")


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
                        f.write(result['all_text_combined'])
                        f.write("\n")
            else:
                # Single file
                f.write(f"{'='*80}\n")
                f.write(f"FILE: {results['file_name']}\n")
                f.write(f"{'='*80}\n")
                f.write(results['all_text_combined'])

        print(f"\nResults saved to: {output_file} (TXT)")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description="Extract all text from stock chart images using Azure Document Intelligence"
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
        "-v", "--verbose",
        action="store_true",
        help="Verbose output"
    )

    args = parser.parse_args()

    # Get Azure credentials
    endpoint = os.getenv("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT")
    api_key = os.getenv("AZURE_DOCUMENT_INTELLIGENCE_KEY")

    if not endpoint or not api_key:
        print("ERROR: Azure credentials not found!")
        print("\nPlease set environment variables:")
        print("  export AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT='https://your-resource.cognitiveservices.azure.com/'")
        print("  export AZURE_DOCUMENT_INTELLIGENCE_KEY='your-api-key'")
        print("\nOr check the README in /Users/kailu/Desktop/Projects/azure-ocr/ for setup instructions.")
        sys.exit(1)

    # Initialize extractor
    extractor = AzureOCRExtractor(endpoint=endpoint, api_key=api_key)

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
        print("1. Your Azure credentials are correct")
        print("2. Your Azure Document Intelligence resource is active")
        print("3. The image file(s) exist and are readable")
        sys.exit(1)


if __name__ == "__main__":
    main()
