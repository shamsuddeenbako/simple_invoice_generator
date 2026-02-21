import streamlit as st
import google.generativeai as genai
from PIL import Image, ImageDraw, ImageFont
import io
import json
import re
import datetime
import os

# 1. SETUP PAGE
st.set_page_config(page_title="Quick Invoice Scanner", page_icon="⚡", layout="centered")

# 2. LOAD API KEY
try:
    if "GOOGLE_API_KEY" in st.secrets:
        os.environ["GOOGLE_API_KEY"] = st.secrets["GOOGLE_API_KEY"]
    if os.environ.get("GOOGLE_API_KEY"):
        genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
        api_status = "✅ API Connected"
    else:
        api_status = "⚠️ Missing Key"
except:
    api_status = "⚠️ Missing Key"

# 3. HELPER FUNCTIONS
def get_model():
    try:
        models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
        flash = [m for m in models if 'flash' in m.lower()]
        return flash[0] if flash else models[0]
    except:
        return "models/gemini-1.5-flash"

def generate_receipt_image(items_list, grand_total):
    width, height = 500, 350 + (len(items_list) * 50)
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    
    try:
        font_h = ImageFont.truetype("arial.ttf", 36)
        font_b = ImageFont.truetype("arial.ttf", 24)
        font_bd = ImageFont.truetype("arialbd.ttf", 24)
    except:
        font_h = ImageFont.load_default()
        font_b = ImageFont.load_default()
        font_bd = ImageFont.load_default()

    draw.text((width//2, 30), "ALH JIBRIN STORE", fill="black", font=font_h, anchor="mm")
    draw.text((width//2, 80), "Quick Receipt", fill="black", font=font_b, anchor="mm")
    draw.text((width//2, 120), datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), fill="black", font=font_b, anchor="mm")
    draw.line([(20, 150), (width-20, 150)], fill="black", width=2)
    
    y = 170
    draw.text((30, y), "QTY", font=font_bd, fill="black")
    draw.text((100, y), "ITEM", font=font_bd, fill="black")
    draw.text((380, y), "TOTAL", font=font_bd, fill="black")
    y += 40

    for i in items_list:
        name = str(i['item'])[:15]
        qty = str(i['qty'])
        line_tot = f"N{i['line_total']:,}"
        
        draw.text((30, y), qty, font=font_b, fill="black")
        draw.text((100, y), name, font=font_b, fill="black")
        draw.text((380, y), line_tot, font=font_b, fill="black")
        y += 40
        
    draw.line([(20, y+10), (width-20, y+10)], fill="black", width=2)
    y += 30
    draw.text((30, y), "TOTAL PAYABLE:", font=font_bd, fill="black")
    draw.text((380, y), f"N{grand_total:,}", font=font_bd, fill="black")
    y += 60
    draw.text((width//2, y), "Thank You!", font=font_b, fill="black", anchor="mm")
    return img

# 4. MAIN APP UI
st.title("⚡ Quick Scanner")
st.write("Write the Item, Quantity, and Price on paper. Snap it. Print it.")
st.caption(f"Status: {api_status}")

# Input Method
input_method = st.radio("Choose Input:", ["📸 Camera", "📂 Upload"], horizontal=True)

if input_method == "📸 Camera":
    image_file = st.camera_input("Snap the handwritten list")
else:
    image_file = st.file_uploader("Upload image", type=['jpg','png','jpeg'])

if image_file and st.button("🖩 Calculate & Generate Receipt"):
    if "Missing" in api_status:
        st.error("Please configure your Google API Key.")
    else:
        with st.spinner("Reading handwriting and calculating..."):
            try:
                img = Image.open(image_file)
                model = genai.GenerativeModel(get_model())
                
                # THE NEW PROMPT: Ask AI to read the price from the paper
                prompt = """
                Analyze this handwritten shopping list. 
                Extract the Quantity, Item Name, and the Unit Price written next to it.
                If no quantity is written, assume 1.
                Ignore any commas in the numbers. Ensure price is an integer.
                Return strictly this JSON format:
                [{"qty": 2, "item": "Sugar", "price": 1500}]
                """
                
                response = model.generate_content([prompt, img])
                match = re.search(r'\[.*\]', response.text, re.DOTALL)
                
                if match:
                    raw_data = json.loads(match.group(0))
                    
                    final_total = 0
                    receipt_data = []
                    
                    for row in raw_data:
                        qty = int(row.get('qty', 1))
                        item_name = str(row.get('item', 'Unknown')).title()
                        unit_price = int(row.get('price', 0))
                        
                        line_total = qty * unit_price
                        final_total += line_total
                        
                        receipt_data.append({
                            "qty": qty,
                            "item": item_name,
                            "unit_price": unit_price,
                            "line_total": line_total
                        })
                    
                    # DISPLAY RESULTS
                    st.success("Calculation Complete!")
                    
                    # Show Data Table
                    st.table(receipt_data)
                    st.metric("Grand Total", f"₦{final_total:,}")
                    
                    st.divider()
                    
                    # Generate and Show Receipt
                    st.subheader("🧾 Your Receipt")
                    rec_img = generate_receipt_image(receipt_data, final_total)
                    st.image(rec_img, width=350)
                    
                    # Download Button
                    buf = io.BytesIO()
                    rec_img.save(buf, format="JPEG")
                    st.download_button(
                        "📥 Download Image for Printing",
                        data=buf.getvalue(),
                        file_name=f"quick_receipt_{datetime.datetime.now().strftime('%H%M%S')}.jpg",
                        mime="image/jpeg"
                    )
                else:
                    st.error("Could not read the list clearly. Please ensure prices are written clearly next to the items.")
                    
            except Exception as e:
                st.error(f"Error processing image: {e}")