from fpdf import FPDF
from docx import Document
from docx.shared import Inches
import os

def generate_pdf_offerte(client, height, weight, width, depth, total_price, image_path, export_dir, 
                         backpoles_active, left_pane_type, right_pane_type, frame_color, roof_material):
    pdf = FPDF()
    pdf.add_page()
    
    # Header
    pdf.set_font("Arial", style='B', size=18)
    pdf.cell(190, 10, txt="TERRAS OVERKAPPING OFFERTE", ln=True, align='C')
    pdf.set_font("Arial", size=10)
    pdf.cell(190, 8, txt="Offerte & Detailed Project Specification", ln=True, align='C')
    pdf.ln(5)
    
    # Insert 3D View Image
    if os.path.exists(image_path):
        pdf.image(image_path, x=15, y=pdf.get_y(), w=180)
        pdf.set_y(pdf.get_y() + 110)
    pdf.ln(5)

    # Client & Specs Summary
    pdf.set_font("Arial", style='B', size=12)
    pdf.cell(190, 8, txt="Client & Project Information", ln=True)
    pdf.set_font("Arial", size=10)
    pdf.cell(190, 6, txt=f"Client Name: {client}", ln=True)
    pdf.cell(190, 6, txt=f"Structure Dimensions: {width}cm (W) x {depth}cm (D) x {height}cm (H)", ln=True)
    pdf.cell(190, 6, txt=f"Estimated Structure Weight: {weight} kg", ln=True)
    pdf.ln(4)

    # Detailed Materials & Configuration Section
    pdf.set_font("Arial", style='B', size=12)
    pdf.cell(190, 8, txt="Materials & Configuration Details", ln=True)
    pdf.set_font("Arial", size=10)
    pdf.cell(190, 6, txt=f"Frame Color: {frame_color}", ln=True)
    pdf.cell(190, 6, txt=f"Roof Material: {roof_material}", ln=True)
    pdf.cell(190, 6, txt=f"Backpoles Enabled: {'Yes' if backpoles_active else 'No'}", ln=True)
    pdf.cell(190, 6, txt=f"Left Side Pane: {left_pane_type if left_pane_type else 'None'}", ln=True)
    pdf.cell(190, 6, txt=f"Right Side Pane: {right_pane_type if right_pane_type else 'None'}", ln=True)
    pdf.ln(6)
    
    # Pricing Summary Table
    pdf.set_font("Arial", style='B', size=12)
    pdf.cell(190, 8, txt="Cost Summary (Excl. VAT)", ln=True)
    
    pdf.set_font("Arial", size=10)
    pdf.cell(120, 6, txt="Terrace Structure & Materials Base", border=1)
    pdf.cell(70, 6, txt=f"EUR {total_price * 0.85:.2f}", border=1, ln=True, align='R')
    pdf.cell(120, 6, txt="Hardware, Seals & Fasteners", border=1)
    pdf.cell(70, 6, txt=f"EUR {total_price * 0.15:.2f}", border=1, ln=True, align='R')
    
    pdf.set_font("Arial", style='B', size=10)
    pdf.cell(120, 7, txt="Total Estimated Price", border=1)
    pdf.cell(70, 7, txt=f"EUR {total_price:.2f}", border=1, ln=True, align='R')
    
    # Save Output
    safe_name = client.replace(' ', '_') if client else "Client"
    filename = os.path.join(export_dir, f"Offerte_{safe_name}.pdf")
    pdf.output(filename)
    return filename



def generate_word_offerte(client, height, weight, width, depth, total_price, image_path, export_dir):
    doc = Document()
    
    # Header
    doc.add_heading('Terras Overkapping Offerte', 0)
    
    # Insert 3D View Image
    if os.path.exists(image_path):
        doc.add_picture(image_path, width=Inches(6.0))
    
    # Body
    p = doc.add_paragraph()
    p.add_run(f"Client Name: ").bold = True
    p.add_run(f"{client}\n")
    
    p.add_run(f"Dimensions: ").bold = True
    p.add_run(f"{width}m (W) x {depth}m (D) x {height}m (H)\n")
    
    p.add_run(f"Estimated Weight: ").bold = True
    p.add_run(f"{weight} kg\n\n")

    p.add_run(f"Estimated Base Materials: ").bold = True
    p.add_run(f"EUR {total_price * 0.85:.2f}\n")
    
    p.add_run(f"Hardware & Fasteners: ").bold = True
    p.add_run(f"EUR {total_price * 0.15:.2f}\n")

    p.add_run(f"Total Price: ").bold = True
    p.add_run(f"EUR {total_price:.2f}\n")
    
    # Save
    safe_name = client.replace(' ', '_') if client else "Client"
    filename = os.path.join(export_dir, f"Offerte_{safe_name}.docx")
    doc.save(filename)
    return filename
