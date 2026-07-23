from fpdf import FPDF
from docx import Document
import os

def generate_pdf_offerte(client, height, weight):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", style='B', size=16)
    
    # Header
    pdf.cell(200, 10, txt="Terrace Offerte", ln=True, align='C')
    pdf.ln(10)
    
    # Body
    pdf.set_font("Arial", size=12)
    pdf.cell(200, 10, txt=f"Client Name: {client}", ln=True)
    pdf.cell(200, 10, txt=f"Terrace Height: {height} m", ln=True)
    pdf.cell(200, 10, txt=f"Weight: {weight} kg", ln=True)
    
    # Save
    filename = f"Offerte_{client.replace(' ', '_')}.pdf"
    pdf.output(filename)
    return filename

def generate_word_offerte(client, height, weight):
    doc = Document()
    
    # Header
    doc.add_heading('Terrace Offerte', 0)
    
    # Body
    doc.add_paragraph(f"Client Name: {client}")
    doc.add_paragraph(f"Terrace Height: {height} m")
    doc.add_paragraph(f"Weight: {weight} kg")
    
    # Save
    filename = f"Offerte_{client.replace(' ', '_')}.docx"
    doc.save(filename)
    return filename
