import PyPDF2
from PyPDF2 import PdfWriter, PdfReader
import os
import sys
from PIL import Image
import io
# python pdf-splitter.py input.pdf output_pages/ --max-size 4.8
def pdf_page_to_image_pdf(page, output_path, max_size_mb, dpi=200):
    """
    Convert a PDF page to an image and back to PDF with compression.
    
    Args:
        page: PDF page object
        output_path: Output file path
        max_size_mb: Maximum file size in MB
        dpi: Initial DPI for rendering (will be reduced if needed)
    """
    import fitz  # PyMuPDF
    
    # Create a temporary single-page PDF
    temp_writer = PdfWriter()
    temp_writer.add_page(page)
    
    temp_pdf = io.BytesIO()
    temp_writer.write(temp_pdf)
    temp_pdf.seek(0)
    
    # Open with PyMuPDF for rendering
    doc = fitz.open(stream=temp_pdf, filetype="pdf")
    page_obj = doc[0]
    
    # Try different DPI and quality settings
    settings = [
        (200, 95),  # High quality
        (150, 90),  # Good quality
        (150, 85),  # Medium-high quality
        (120, 80),  # Medium quality
        (100, 75),  # Lower quality
        (100, 70),  # Low quality
        (80, 65),   # Very low quality
        (72, 60),   # Minimum quality
    ]
    
    for dpi, quality in settings:
        # Render page to image
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page_obj.get_pixmap(matrix=mat)
        
        # Convert to PIL Image
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        
        # Save as compressed image in memory
        img_buffer = io.BytesIO()
        img.save(img_buffer, format='JPEG', quality=quality, optimize=True)
        img_buffer.seek(0)
        
        # Create new PDF from image
        img_for_pdf = Image.open(img_buffer)
        pdf_buffer = io.BytesIO()
        img_for_pdf.save(pdf_buffer, format='PDF', quality=quality, optimize=True)
        pdf_buffer.seek(0)
        
        # Write to output file
        with open(output_path, 'wb') as f:
            f.write(pdf_buffer.getvalue())
        
        # Check file size
        file_size_mb = os.path.getsize(output_path) / (1024 * 1024)
        
        if file_size_mb <= max_size_mb:
            doc.close()
            return file_size_mb, dpi, quality
    
    doc.close()
    # Return the smallest we could achieve
    return file_size_mb, 72, 60

def get_file_size_mb(filepath):
    """Get file size in MB."""
    return os.path.getsize(filepath) / (1024 * 1024)

def split_pdf(input_pdf_path, output_folder=None, max_size_mb=None):
    """
    Split a PDF file into individual pages with optional size limit.
    
    Args:
        input_pdf_path: Path to the input PDF file
        output_folder: Folder to save individual pages (optional)
        max_size_mb: Maximum file size in MB (optional, e.g., 4.8)
    """
    # Check if PyMuPDF is available for aggressive compression
    try:
        import fitz
        has_pymupdf = True
    except ImportError:
        has_pymupdf = False
        if max_size_mb:
            print("Warning: For better compression, install PyMuPDF: pip install PyMuPDF")
            print("Falling back to basic compression...\n")
    
    # Get the base filename without extension
    base_name = os.path.splitext(os.path.basename(input_pdf_path))[0]
    
    # Set output folder to current directory if not specified
    if output_folder is None:
        output_folder = os.path.dirname(input_pdf_path) or '.'
    
    # Create output folder if it doesn't exist
    os.makedirs(output_folder, exist_ok=True)
    
    try:
        # Open the PDF file
        with open(input_pdf_path, 'rb') as pdf_file:
            pdf_reader = PdfReader(pdf_file)
            total_pages = len(pdf_reader.pages)
            
            print(f"Processing '{input_pdf_path}'...")
            print(f"Total pages: {total_pages}")
            if max_size_mb:
                print(f"Max file size: {max_size_mb} MB")
                if has_pymupdf:
                    print("Using aggressive image compression (PyMuPDF)\n")
            
            # Iterate through each page
            for page_num in range(total_pages):
                # Create output filename (page numbers start at 1)
                output_filename = f"{base_name}_page_{page_num}.pdf"
                output_path = os.path.join(output_folder, output_filename)
                
                page = pdf_reader.pages[page_num]
                
                # If max size is set, check if compression is needed
                if max_size_mb:
                    # First, create the page without compression to check its size
                    pdf_writer = PdfWriter()
                    pdf_writer.add_page(page)
                    
                    with open(output_path, 'wb') as output_file:
                        pdf_writer.write(output_file)
                    
                    file_size = get_file_size_mb(output_path)
                    
                    # If already under the limit, keep it as-is
                    if file_size <= max_size_mb:
                        print(f"Created: {output_filename} ({file_size:.2f} MB) [no compression needed]")
                    # If over the limit and PyMuPDF is available, compress it
                    elif has_pymupdf:
                        try:
                            file_size, dpi, quality = pdf_page_to_image_pdf(
                                page, output_path, max_size_mb
                            )
                            
                            if file_size <= max_size_mb:
                                print(f"Created: {output_filename} ({file_size:.2f} MB) [compressed - DPI: {dpi}, Quality: {quality}]")
                            else:
                                print(f"Warning: {output_filename} ({file_size:.2f} MB) - compressed to minimum settings")
                        except Exception as e:
                            print(f"Error compressing {output_filename}: {e}")
                            print(f"Kept original: {output_filename} ({file_size:.2f} MB)")
                    else:
                        print(f"Warning: {output_filename} ({file_size:.2f} MB) exceeds limit (install PyMuPDF for compression)")
                else:
                    # No size limit or PyMuPDF not available - just create the page normally
                    pdf_writer = PdfWriter()
                    pdf_writer.add_page(page)
                    
                    with open(output_path, 'wb') as output_file:
                        pdf_writer.write(output_file)
                    
                    file_size = get_file_size_mb(output_path)
                    print(f"Created: {output_filename} ({file_size:.2f} MB)")
            
            print(f"\nSuccessfully split {total_pages} pages into '{output_folder}'")
            
    except FileNotFoundError:
        print(f"Error: File '{input_pdf_path}' not found.")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    # Check command line arguments
    if len(sys.argv) < 2:
        print("Usage: python pdf_splitter.py <input_pdf> [output_folder] [--max-size SIZE_MB]")
        print("Example: python pdf_splitter.py document.pdf")
        print("Example: python pdf_splitter.py document.pdf output_pages/")
        print("Example: python pdf_splitter.py document.pdf output_pages/ --max-size 4.8")
        print("\nNote: For best compression, install: pip install PyMuPDF Pillow")
        sys.exit(1)
    
    input_pdf = sys.argv[1]
    output_folder = None
    max_size_mb = None
    
    # Parse arguments
    i = 2
    while i < len(sys.argv):
        if sys.argv[i] == '--max-size' and i + 1 < len(sys.argv):
            try:
                max_size_mb = float(sys.argv[i + 1])
                i += 2
            except ValueError:
                print(f"Error: Invalid max size value '{sys.argv[i + 1]}'")
                sys.exit(1)
        elif not output_folder and not sys.argv[i].startswith('--'):
            output_folder = sys.argv[i]
            i += 1
        else:
            i += 1
    
    split_pdf(input_pdf, output_folder, max_size_mb)