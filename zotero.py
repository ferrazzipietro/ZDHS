import dropbox
from bs4 import BeautifulSoup
import base64
from PIL import Image, UnidentifiedImageError
from io import BytesIO
import argparse
import os
import re
try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv():
        return False

ACCESS_TOKEN = None

def dropbox_connect():
    """Create a connection to Dropbox."""
    try:
        if not ACCESS_TOKEN:
            raise ValueError("DROPBOX_ACCESS_TOKEN is missing. Set it in the .env file.")
        dbx = dropbox.Dropbox(ACCESS_TOKEN)
        return dbx
    except Exception as e:
        print('Error connecting to Dropbox with access token:', str(e))
        return None


def search_and_download_file_from_dropbox_list(dbx, dropbox_folder, local_file_path_list):
    """Recursively search for a file in Dropbox subdirectories and download it."""

    try:
        # List all files and folders in the current folder
        result = dbx.files_list_folder(dropbox_folder)
        # Loop through all entries (files and folders)
        for entry in result.entries:
            if isinstance(entry, dropbox.files.FileMetadata) and entry.name in local_file_path_list.keys():
                if not os.path.exists(local_file_path_list[entry.name]):
                    metadata, response = dbx.files_download(path=entry.path_lower)
                    with open(local_file_path_list.pop(entry.name), 'wb') as f:
                        f.write(response.content)
                    print(f"Downloaded {entry.name} from {entry.path_lower}.")
                    if len(local_file_path_list) == 0:
                        return True  # Download successful
                else:
                    return True  # File already exists locally
            elif isinstance(entry, dropbox.files.FolderMetadata):
                subfolder_path = entry.path_lower
                print(f"Recursing into folder: {subfolder_path}")
                end_cond = search_and_download_file_from_dropbox_list(dbx, subfolder_path, local_file_path_list=local_file_path_list)
                if end_cond:
                    return True  # File found and downloaded in subfolder
        return False  # File not found in this folder or subfolders

    except Exception as e:
        print(f"Error searching or downloading {entry.name} from Dropbox: {str(e)}")
        return False

def image_to_base64(local_image_path):
    """Convert an image file to a base64 string."""
    # print('local_image_path: ', local_image_path)
    try:
        with open(local_image_path, 'rb') as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
            return f"data:image/jpeg;base64,{encoded_string}"
    except FileNotFoundError:
        print(f"Image file not found: {local_image_path}")
        return None


def append_image_to_html_report_specific_section(attachment_section, local_image_path, image_file_name, soup, html_file_path, max_size=500):
    """Append the downloaded image as a base64 string to the specific attachment section in the HTML report."""
    
    # Use the map to ensure we're appending only to the correct attachment section
    base64_image = image_to_base64(local_image_path)

    # Create a new <li> and <img> tag with base64 image data
    new_img_tag = soup.new_tag('img', src=base64_image, alt="", style=f"max-width:{max_size}px;")
    new_li_tag = soup.new_tag('li')
    new_li_tag.append(new_img_tag)

    # Append the new <li> tag to the specific attachment section
    attachment_section.append(new_li_tag)

    # Save the updated HTML back to the file
    with open(html_file_path, 'w', encoding='utf-8') as file:
        file.write(str(soup))
    print(f"Appended {image_file_name} to the correct attachment section.")



def process_report_images_new(html_report_path, dropbox_base_folder, verbose=False, max_size_images=500):
    dbx = dropbox_connect()  # Initialize Dropbox connection
    if not dbx:
        print("Failed to connect to Dropbox.")
        return

    # Open the HTML report to find the files in the "Allegati" section
    with open(html_report_path, 'r', encoding='utf-8') as file:
        soup = BeautifulSoup(file, 'html.parser')

    # Find all <li> elements with class 'item' (each item section)
    item_sections = soup.find_all('li', class_='item')
    file_name_list = []
    # Loop through each item section
    for item_section in item_sections:
        if verbose: 
            print('item_section: \n\n', item_section, '\n\n\n')
        item_id = item_section.get('id')
        if verbose: 
            print('item_id: ', item_id, '\n\n\n')

        # Extract the item title (h2 tag within the item section)
        item_title = item_section.find('h2').text if item_section.find('h2') else 'Unknown Title'
        if verbose: 
            print('item_title: ', item_title, '\n\n\n')

        # Find all "Attachments" sections within this item
        attachment_sections = item_section.find_all('ul', class_='attachments')

        # Loop through each attachments section
        for attachment_section in attachment_sections:
            for li_tag in attachment_section.find_all('li'):
                if verbose: print('li_tag: \n\n', li_tag, '\n\n\n')
                li_tag_id = li_tag.get('id')
                if verbose: print('li_tag_id: ', li_tag_id, '\n\n\n')
                file_name = li_tag.get_text().strip()  # Get the filename from the list item
                if verbose: print('file_name: ', file_name)
                if file_name: 
                    file_name_list.append(file_name.replace('-', ' '))
    file_name_list_local_path = {}
    for file_name in file_name_list:
        if not os.path.exists('images'):
            os.makedirs('images')
        file_name_list_local_path[file_name] = f'./images/{file_name}'
    if verbose: print('file_name_list_local_path: ', file_name_list_local_path)
                
    # Step 1: Search and download the image from any subdirectory in Dropbox
    success = search_and_download_file_from_dropbox_list(dbx=dbx, dropbox_folder=dropbox_base_folder, local_file_path_list=file_name_list_local_path.copy())
    print('success: ', success) 
    if success:
        for item_section in item_sections:
            attachment_sections = item_section.find_all('ul', class_='attachments')
            for attachment_section in attachment_sections:
                for li_tag in attachment_section.find_all('li'):
                    file_name = li_tag.get_text().strip()  # Get the filename from the list item
                    if file_name in file_name_list_local_path.keys():
                        # print('file_name: ', file_name)
                        append_image_to_html_report_specific_section(attachment_section=attachment_section, 
                                                                    local_image_path=file_name_list_local_path[file_name], 
                                                                    image_file_name=file_name, soup=soup, 
                                                                    html_file_path=html_report_path,
                                                                     max_size=max_size_images )
        return soup
    else:
        print(f"File {file_name} not found in Dropbox.")

# Function to process each item
def process_item(item):
    # Remove "Tipo di elemento" row
    tipo_row = item.find('th', string='Tipo di elemento')
    if tipo_row:
        tipo_row.parent.decompose()
    
    # Remove "Data inserimento" and "Data ultima modifica" rows
    for field in ['Data inserimento', 'Data ultima modifica']:
        row = item.find('th', string=field)
        if row:
            row.parent.decompose()
    
    # Change "Extra" to "descrizione note"
    extra_row = item.find('th', string='Extra')
    if extra_row:
        extra_row.string = 'Descrizione'
    
    # Change "Luogo di edizione" to "note"
    luogo_row = item.find('th', string='Luogo di edizione')
    if luogo_row:
        luogo_row.string = 'Note'
    
    # Reorder elements
    table = item.find('table')
    if table:
        rows = table.find_all('tr')
        new_order = ['Archivio', 'Collocazione', 'Tipo', 'Data', 'Autore', 'Descrizione', 'Note']
        new_rows = sorted(rows, key=lambda row: new_order.index(row.th.string) if row.th.string in new_order else len(new_order))
        table.clear()
        for row in new_rows:
            table.append(row)
    

def sort_items_by_date(soup):
    """
    Sort items in the HTML document by their 'Data' field in ascending chronological order.
    
    Args:
        soup (BeautifulSoup): The BeautifulSoup object containing the HTML content
        
    Returns:
        BeautifulSoup: The modified soup object with sorted items
    """
    dict_roman_to_centuries = {'XI': '1000', 'XII': '1100', 'XIII': '1200', 'XIV': '1300', 'XV': '1400', 'XVI': '1500', 'XVII': '1600', 'XVIII': '1700', 'XIX': '1800', 'XX': '1900', 'XXI': '2000'}
    
    def extract_date(item):
        # Find the 'Data' row in the item
        data_row = item.find('th', string='Data')
        if data_row and data_row.find_next_sibling('td'):
            date_text = data_row.find_next_sibling('td').get_text(strip=True)
            try:
                date_text = str(int(date_text))
            except ValueError:
                date_text = date_text.replace('ca.', '').replace('c.a.', '').replace('ca', '').replace('ante', '').replace('post', '').replace('[', '').replace(']','').replace('secolo', '').strip()
                try:
                    date_text = str(int(date_text))
                except ValueError:
                    if date_text in dict_roman_to_centuries.keys():
                        date_text = dict_roman_to_centuries[date_text]
                        return date_text
                    date_text = re.match(r"(\d{4})", date_text)
                    date_text = date_text.group(1) if date_text else ''
                    if not date_text:
                        date_text = ''

            # Return the date text for sorting
            return date_text
        return ''  # Return empty string for items without dates
    
    # Search for items directly, without relying on a specific container
    items = soup.find_all('li', class_='item')
    
    if not items:
        print("No items found in the HTML")
        return soup
    
    # Sort the items based on the date
    sorted_items = sorted(items, key=extract_date)
    
    # Find the parent of the first item to use as the container
    parent_container = items[0].parent
    
    # Clear the container and append sorted items
    parent_container.clear()
    for item in sorted_items:
        parent_container.append(item)
    
    return soup

def remove_attachment_strings(soup):
    """
    Remove only the attachment strings from the HTML content.
    """    
    attachments = soup.select('.attachments')
    for attachment in attachments:
        for li in attachment.find_all('li'):
            if li.string is not None:
                li.string = ''
            # if not li.find('img'):  # Check if the item contains no <img> tags
            #     li.decompose()  # 
    return soup

def remove_attachment_title(soup):
    h3_attachments = soup.find_all("h3", class_="attachments")
    for h3 in h3_attachments:
        h3.string = ''
    return soup


def resize_images_in_html(soup, default_width=500, default_height=500):
    
    for img_tag in soup.find_all('img'):
        img_data = img_tag['src']
        
        if img_data.startswith('data:image'):
            # Extract base64 data
            base64_str = img_data.split(',')[1]
            try:
                img = Image.open(BytesIO(base64.b64decode(base64_str)))
            except UnidentifiedImageError:
                continue
            
            # Determine orientation and resize
            if img.width > img.height:  # Horizontal
                new_width = default_width
                new_height = int(img.height * (default_width / img.width))
            else:  # Vertical
                new_height = default_height
                new_width = int(img.width * (default_height / img.height))
            
            resized_img = img.resize((new_width, new_height))
            
            # Convert back to base64
            buffer = BytesIO()
            resized_img.save(buffer, format=img.format)
            base64_resized = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            # Update the img tag
            img_tag['src'] = f"data:image/{img.format.lower()};base64,{base64_resized}"
    
    return soup


def parse_args():
    parser = argparse.ArgumentParser(
        description='Process Zotero HTML report and embed Dropbox images.'
    )
    parser.add_argument(
        '--html-report-path',
        required=True,
        help='Path to the input Zotero HTML report file.'
    )
    parser.add_argument(
        '--dropbox-folder',
        required=True,
        help='Dropbox folder path where attachments are searched recursively.'
    )
    parser.add_argument(
        '--max-size-images',
        type=int,
        default=500,
        help='Max image width/height in pixels (default: 500).'
    )
    parser.add_argument(
        '--tmp-file-path',
        default='modified_report_tmp.html',
        help='Path for intermediate temporary HTML output.'
    )
    parser.add_argument(
        '--final-report-path',
        default='FINAL_REPORT.html',
        help='Path for final processed report.'
    )
    return parser.parse_args()


def main():
    global ACCESS_TOKEN
    load_dotenv()
    ACCESS_TOKEN = os.getenv('DROPBOX_ACCESS_TOKEN')

    args = parse_args()
    html_report_path = args.html_report_path
    dropbox_folder = args.dropbox_folder
    max_size_images = args.max_size_images
    tmp_file_path = args.tmp_file_path
    final_report_path = args.final_report_path

    # Load and clean the HTML content first.
    with open(html_report_path, 'r', encoding='utf-8', errors='replace') as file:
        html_content = file.read()
    soup = BeautifulSoup(html_content, 'html.parser')
    for item in soup.find_all('li', class_='item'):
        process_item(item)
    with open(tmp_file_path, 'w', encoding='utf-8') as file:
        file.write(str(soup))

    print(f"\n\n\n******\nHTML has been cleaned and saved as {tmp_file_path}\n******\n\nStarting image processing...\n\n\n")

    soup = process_report_images_new(tmp_file_path, dropbox_folder, max_size_images=max_size_images)
    with open(tmp_file_path, 'w', encoding='utf-8') as file:
        file.write(str(soup))

    print("Starting image processing... DONE\n\n\nStarting date sorting...\n\n\n")

    with open(tmp_file_path, 'r', encoding='utf-8', errors='replace') as file:
        html_content = file.read()
    soup = BeautifulSoup(html_content, 'html.parser')
    soup = sort_items_by_date(soup)
    with open(tmp_file_path, 'w', encoding='utf-8') as file:
        file.write(str(soup))

    print("Starting date sorting... DONE\n\n\nStarting last cleaning up...\n\n\n")
    with open(tmp_file_path, 'r', encoding='utf-8', errors='replace') as file:
        html_content = file.read()
    soup = BeautifulSoup(html_content, 'html.parser')
    soup = remove_attachment_strings(soup)
    soup = remove_attachment_title(soup)
    with open(tmp_file_path, 'w', encoding='utf-8') as file:
        file.write(str(soup))
    print("Starting last cleaning up... DONE\n\n\nStarting resizing images...\n\n\n")
    with open(tmp_file_path, 'r', encoding='utf-8', errors='replace') as file:
        html_content = file.read()
    soup = BeautifulSoup(html_content, 'html.parser')
    soup = resize_images_in_html(soup, default_width=max_size_images, default_height=max_size_images)
    with open(final_report_path, 'w', encoding='utf-8') as file:
        file.write(str(soup))


if __name__ == '__main__':
    main()