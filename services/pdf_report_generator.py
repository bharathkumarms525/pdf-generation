from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from datetime import datetime
import os
import logging
from pathlib import Path
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF
from reportlab.lib.colors import Color
import requests
from io import BytesIO
from PIL import Image as PILImage, ImageDraw  # Add ImageDraw import
import numpy as np  # Add numpy for image processing

class VehicleDamageReportGenerator:
    def __init__(self):
        self.stylesheet = getSampleStyleSheet()
        self.styles = self.stylesheet['Normal'].clone('CustomNormal')  # Clone with a name
        self._setup_custom_styles()
        
    def _setup_custom_styles(self):
        # Use system fonts for now
        self.default_font = 'Helvetica'
        self.default_bold_font = 'Helvetica-Bold'
        
        # Colors from HTML
        self.PRIMARY_COLOR = colors.HexColor('#015386')  # ReadyAssist blue
        self.HEADER_BG = colors.HexColor('#FAC61C')  # Light yellow - will be used for table headers
        self.GRAY_BG = colors.HexColor('#F3F4F6')  # Light gray
        
        # Create custom styles
        self.custom_styles = {}
        
        # Title style - keep original size for main header
        self.custom_styles['Title'] = ParagraphStyle(
            'CustomTitle',
            parent=self.stylesheet['Normal'],
            fontName=self.default_bold_font,
            fontSize=24,
            textColor=self.PRIMARY_COLOR,
            spaceAfter=0,
            spaceBefore=6,
            leading=28,
            alignment=0
        )
        
        # Subtitle style - keep original size for main header
        self.custom_styles['Subtitle'] = ParagraphStyle(
            'CustomSubtitle',
            parent=self.stylesheet['Normal'],
            fontName=self.default_font,
            fontSize=12,
            textColor=colors.gray,
            spaceAfter=0,
            spaceBefore=2,
            leading=14
        )
        
        # Section Header style - adjust spacing
        self.custom_styles['SectionHeader'] = ParagraphStyle(
            'CustomSectionHeader',
            parent=self.stylesheet['Normal'],
            fontName=self.default_bold_font,
            fontSize=10,
            textColor=colors.black,
            spaceBefore=12,  # Add space before header
            spaceAfter=6,    # Consistent space after header
            leading=12,
            leftIndent=15,
            firstLineIndent=0,
            alignment=0
        )
        
        # Subsection Header style - reduced size
        self.custom_styles['SubsectionHeader'] = ParagraphStyle(
            'CustomSubsectionHeader',
            parent=self.stylesheet['Normal'],
            fontName=self.default_font,
            fontSize=9,
            textColor=colors.gray,
            spaceBefore=6,
            spaceAfter=4,
            leading=11
        )

    def _create_rounded_image(self, image, corner_radius=30):
        """Create a rounded corner version of the input image"""
        # Convert to RGBA if not already
        if image.mode != 'RGBA':
            image = image.convert('RGBA')

        # Create a mask with rounded corners
        mask = PILImage.new('L', image.size, 0)
        draw = ImageDraw.Draw(mask)
        
        # Draw a rounded rectangle
        width, height = image.size
        draw.rounded_rectangle([(0, 0), (width, height)], corner_radius, fill=255)

        # Create output image with same size and mode as input
        output = PILImage.new('RGBA', image.size, (255, 255, 255, 0))
        
        # Paste using the mask
        output.paste(image, (0, 0), mask)
        
        return output

    def get_image_or_placeholder(self, url=None, placeholder_type="default", size=(250, 250), corner_radius=30):
        """Load image from URL or return placeholder with rounded corners"""
        try:
            if url:
                logging.info(f"Loading image from URL: {url}")
                response = requests.get(url, timeout=30, verify=False)
                response.raise_for_status()
                img_data = BytesIO(response.content)
                
                # Load with PIL
                pil_img = PILImage.open(img_data)
                
                # Convert to RGB if necessary
                if pil_img.mode not in ('RGB', 'RGBA'):
                    pil_img = pil_img.convert('RGB')
                
                # Resize image maintaining aspect ratio
                aspect = float(pil_img.size[0]) / float(pil_img.size[1])
                if aspect > size[0] / size[1]:
                    new_width = size[0]
                    new_height = int(new_width / aspect)
                else:
                    new_height = size[1]
                    new_width = int(new_height * aspect)
                
                pil_img = pil_img.resize((new_width, new_height), PILImage.Resampling.LANCZOS)
                
                # Add rounded corners
                rounded_img = self._create_rounded_image(pil_img, corner_radius)
                
                # Save to BytesIO
                output_buffer = BytesIO()
                rounded_img.save(output_buffer, format='PNG')
                output_buffer.seek(0)
                
                # Create ReportLab image
                img = Image(output_buffer)
                img.drawWidth = new_width
                img.drawHeight = new_height
                return img
                
            else:
                logging.info(f"No URL provided, using placeholder: {placeholder_type}")
                return self._create_image_placeholder(*size, placeholder_type)
                
        except Exception as e:
            logging.error(f"Failed to load image from {url}: {str(e)}")
            return self._create_image_placeholder(*size, placeholder_type)

    def _create_header(self, story):
        # QR code without box and text
        try:
            qr_code = Image("static/images/qr_code.png", width=0.8*inch, height=0.8*inch)
            qr_table = Table(
                [[qr_code]],
                colWidths=[0.8*inch],
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                ])
            )
        except Exception as e:
            # Fallback if QR code image is not found
            logging.warning(f"QR code image not found: {str(e)}")
            qr_table = Table(
                [[Paragraph("QR", 
                         ParagraphStyle('QR',
                                      parent=self.stylesheet['Normal'],
                                      fontSize=10,
                                      textColor=colors.black,
                                      fontName='Helvetica',
                                      alignment=1))]],
                colWidths=[0.8*inch],
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                ])
            )

        # Logo and company name
        try:
            logging.info("Attempting to load ReadyAssist logo...")
            logo_path = "static/images/readyassist_logo.png"  # Updated to match actual filename
            if not os.path.exists(logo_path):
                logging.error(f"Logo file not found at {logo_path}")
                raise FileNotFoundError(f"Logo file not found at {logo_path}")
                
            logo_row = Table(
                [[
                    Image(logo_path, width=0.3*inch, height=0.3*inch),
                    Paragraph("ReadyAssist", 
                            ParagraphStyle('Logo', 
                                         parent=self.stylesheet['Normal'],
                                         fontSize=18,
                                         textColor=colors.black,
                                         fontName='Helvetica-Bold',
                                         leading=18,
                                         spaceBefore=0,
                                         spaceAfter=0))
                ]],
                colWidths=[0.35*inch, 2*inch],
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                ])
            )
        except Exception as e:
            logging.error(f"Error loading logo: {str(e)}")
            # Fallback to text-only version
            logo_row = Table(
                [[Paragraph("ReadyAssist", 
                          ParagraphStyle('Logo', 
                                       parent=self.stylesheet['Normal'],
                                       fontSize=18,
                                       textColor=colors.black,
                                       fontName='Helvetica-Bold',
                                       leading=18,
                                       spaceBefore=0,
                                       spaceAfter=0))]],
                colWidths=[2.35*inch],
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                ])
            )

        # Create header content in a single table for better control
        header_content = [
            [logo_row, qr_table],  # Changed claims_box to qr_table
            [Paragraph("Comprehensive Vehicle Report", 
                      ParagraphStyle('CustomTitle',
                                   parent=self.stylesheet['Normal'],
                                   fontName='Helvetica-Bold',
                                   fontSize=20,
                                   textColor=colors.HexColor('#015386'),
                                   leading=24,  # Increased leading
                                   spaceBefore=0,
                                   spaceAfter=6)), ''],  # Added spaceAfter
            [Paragraph("A system generated report by AI operated Impact Analysis system", 
                      ParagraphStyle('CustomSubtitle',
                                   parent=self.stylesheet['Normal'],
                                   fontName='Helvetica',
                                   fontSize=10,
                                   textColor=colors.gray,
                                   leading=14,  # Increased leading
                                   spaceBefore=4,  # Added spaceBefore
                                   spaceAfter=0)), '']
        ]

        # Create the main header table with adjusted row heights
        header_table = Table(
            header_content,
            colWidths=[5.8*inch, 1.2*inch],
            rowHeights=[0.4*inch, 0.35*inch, 0.25*inch],  # Increased heights for title and subtitle rows
            style=TableStyle([
                ('SPAN', (0, 1), (1, 1)),  # Span title across both columns
                ('SPAN', (0, 2), (1, 2)),  # Span subtitle across both columns
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                ('TOPPADDING', (0, 0), (-1, -1), 0),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
            ])
        )
        
        story.append(header_table)
        story.append(Spacer(1, 15))  # Reduced spacing after header

    def _create_table_with_image(self, title, data, should_add_image_placeholder=False):
        elements = []
        
        if len(data) > 1:
            # Create the main data table with adjusted widths
            main_table = Table(
                data,
                colWidths=[2*inch, 3*inch],  # Adjusted column widths
                style=TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), self.HEADER_BG),
                    ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('TOPPADDING', (0, 0), (-1, -1), 2),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                    ('LEFTPADDING', (0, 0), (-1, -1), 4),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
                    ('WORDWRAP', (0, 0), (-1, -1), True),
                ])
            )
            
            # Create the heading with adjusted indent
            heading_table = Table(
                [[Paragraph(title, ParagraphStyle(
                    'SectionHeader',
                    parent=self.stylesheet['Normal'],
                    fontName='Helvetica-Bold',
                    fontSize=10,
                    textColor=colors.black,
                    spaceBefore=0,
                    spaceAfter=4,
                    leading=12,
                    leftIndent=30,  # Increased left indent
                    firstLineIndent=0,
                    alignment=0
                ))]],
                colWidths=[5*inch],  # Adjusted width
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 30),  # Added left padding
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ])
            )
            
            # Create container with adjusted spacing
            container = Table(
                [[heading_table], [main_table]],
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                ])
            )
            
            elements.append(container)
            elements.append(Spacer(1, 8))
            
        return elements

    def _create_damage_analysis_section(self, story, data):
        # Create section header with consistent margin
        story.append(Paragraph("Damage Analysis", self.custom_styles['SectionHeader']))
        story.append(Spacer(1, 4))  # Add a small spacer after the header
        damage_data = []
        damage_data.append(['Component', 'OBSERVATION', 'RECOMMENDATION'])
        
        damage_analysis = data.get('Damage Analysis', {})
        for component, details in damage_analysis.items():
            damage_data.append([
                Paragraph(component, ParagraphStyle('Component', 
                                                  parent=self.stylesheet['Normal'],
                                                  fontSize=8,
                                                  wordWrap='CJK')),
                Paragraph(details.get('Observation', 'N/A'), ParagraphStyle('Observation',
                                                                          parent=self.stylesheet['Normal'],
                                                                          fontSize=8,
                                                                          wordWrap='CJK')),
                Paragraph(details.get('Recommendation', 'N/A'), ParagraphStyle('Recommendation',
                                                                             parent=self.stylesheet['Normal'],
                                                                             fontSize=8,
                                                                             wordWrap='CJK'))
            ])
        
        # Create a table without space for image
        damage_table = Table(
            damage_data,
            colWidths=[2.3*inch, 2.3*inch, 2.4*inch],  # Adjusted for full width
            style=TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.HEADER_BG),  # Changed from GRAY_BG to HEADER_BG
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('TOPPADDING', (0, 0), (-1, -1), 2),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                ('LEFTPADDING', (0, 0), (-1, -1), 4),
                ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
            ])
        )
        
        story.append(damage_table)
        story.append(Spacer(1, 8))

    def _create_repair_costs_section(self, story, data):
        # Add page break before repair costs section
        story.append(PageBreak())
        story.append(Paragraph("Repair Cost Estimation", self.custom_styles['SectionHeader']))
        
        repair_costs = data.get('Repair Cost Estimation (INR)', {})
        if not repair_costs:
            return
            
        repair_data = [['Component', 'COST']]
        
        cost_style = ParagraphStyle(
            'Cost',
            parent=self.stylesheet['Normal'],
            fontSize=8,
            fontName='Helvetica',
            alignment=2
        )
        
        # Add all components except Total Repair Cost
        for component, cost in repair_costs.items():
            if component != 'Total Repair Cost':
                repair_data.append([
                    component,
                    Paragraph("Rs. " + "{:,}".format(cost) if isinstance(cost, (int, float)) else str(cost), cost_style)
                ])
        
        # Add Total Repair Cost at the end if it exists
        if 'Total Repair Cost' in repair_costs:
            repair_data.append([
                'Total Repair Cost',
                Paragraph("Rs. " + "{:,}".format(repair_costs['Total Repair Cost']), cost_style)
            ])
        
        # Create repair costs table with full width
        if len(repair_data) > 1:  # Only create table if we have data
            repair_table = Table(
                repair_data,
                colWidths=[5.5*inch, 1.5*inch],
                style=TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), self.GRAY_BG),
                    ('BACKGROUND', (0, -1), (-1, -1), self.GRAY_BG),
                    ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('TOPPADDING', (0, 0), (-1, -1), 2),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                    ('LEFTPADDING', (0, 0), (-1, -1), 4),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
                ])
            )
            story.append(repair_table)
            story.append(Spacer(1, 8))

    def _create_market_valuation_section(self, story, data):
        story.append(Paragraph("Market Valuation (INR)", self.custom_styles['SectionHeader']))
        
        # Create cost style for rupee values
        cost_style = ParagraphStyle(
            'Cost',
            parent=self.stylesheet['Normal'],
            fontSize=8,
            fontName='Helvetica',
            alignment=2  # Right alignment
        )
        
        # Main valuation table
        market_valuation = data.get('Market Valuation (INR)', {})
        valuation_data = [['Parameter', 'DETAILS']]
        
        # Map of keys to display names and their values
        value_keys = [
            ('Pre-Accident Value', 'Pre-Accident Value'),
            ('Post-Accident Value', 'Post-Accident Value'),
            ('Salvage Value', 'Salvage Value'),
            ('Estimated Value After Repairs', 'Estimated Value After Repairs')
        ]
        
        # Add rows for each value
        for key, display_name in value_keys:
            value = market_valuation.get(key, 0)
            if isinstance(value, (int, float)):
                formatted_value = f"Rs. {value:,}" if value > 0 else "Not Available"
            else:
                formatted_value = str(value) if value else "Not Available"
            valuation_data.append([display_name, Paragraph(formatted_value, cost_style)])
        
        # Create and add the valuation table
        valuation_table = Table(
            valuation_data,
            colWidths=[4*inch, 3*inch],
            style=TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.HEADER_BG),  # Yellow header
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 1), (1, -1), 'RIGHT'),  # Right-align values
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('LEFTPADDING', (0, 0), (-1, -1), 4),
                ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
            ])
        )
        story.append(valuation_table)
        story.append(Spacer(1, 8))
        
        # Add Market Quotes section if available
        market_quotes = market_valuation.get('Market Quotes', [])
        if market_quotes and any(quote.get('Value', 0) > 0 for quote in market_quotes):
            story.append(Paragraph("Market Quotes", self.custom_styles['SubsectionHeader']))
            quotes_data = [['Dealer', 'VALUE']]
            
            for quote in market_quotes:
                if quote.get('Value', 0) > 0:  # Only add quotes with non-zero values
                    quotes_data.append([
                        quote.get('Dealer', 'N/A'),
                        Paragraph(f"Rs. {quote['Value']:,}", cost_style)
                    ])
            
            if len(quotes_data) > 1:  # Only create table if we have quotes
                quotes_table = Table(
                    quotes_data,
                    colWidths=[4*inch, 3*inch],
                    style=TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), self.HEADER_BG),
                        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 8),
                        ('TOPPADDING', (0, 0), (-1, -1), 4),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                        ('LEFTPADDING', (0, 0), (-1, -1), 4),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
                    ])
                )
                story.append(quotes_table)
                story.append(Spacer(1, 8))

    def _create_image_placeholder(self, width=250, height=250, placeholder_type="default"):
        """Create a rounded rectangle for the image placeholder with consistent size
        placeholder_type can be: 'default', 'dashcam', 'damage'"""
        d = Drawing(width, height)
        
        # Create a rounded rectangle with reduced corner radius
        r = Rect(0, 0, width, height, rx=8, ry=8)  # Reduced corner radius from 15 to 8
        r.fillColor = Color(0.95, 0.95, 0.95)  # Light gray background
        r.strokeColor = Color(0.7, 0.7, 0.7)  # Gray border
        r.strokeWidth = 1
        
        d.add(r)
        
        # Add placeholder text based on type
        placeholder_text = {
            "default": "Image Placeholder",
            "dashcam": "Dashcam Image",
            "damage": "Damage Image"
        }.get(placeholder_type, "Image Placeholder")
        
        s = String(width/2, height/2, placeholder_text, textAnchor="middle")
        s.fontName = "Helvetica"
        s.fontSize = 10
        s.fillColor = Color(0.5, 0.5, 0.5)  # Gray text
        d.add(s)
        
        return d

    def _create_image_placeholders_grid(self, story, image_urls=None):
        """Create a 2x2 grid of images with proper spacing and consistent styling"""
        # Set up dimensions
        placeholder_width = 250
        placeholder_height = 250
        spacing = 20
        
        # Process images
        image_urls = image_urls or []
        logging.info(f"Processing {len(image_urls)} images for grid")
        
        # Create images with appropriate placeholders for all images
        images = []
        for i, url in enumerate(image_urls[:4]):
            logging.info(f"Processing image {i+1} of {len(image_urls)}: {url}")
            images.append(self.get_image_or_placeholder(
                url, 
                "damage",
                size=(placeholder_width, placeholder_height),
                corner_radius=30
            ))
        
        # Fill remaining slots with appropriate placeholders
        while len(images) < 4:
            logging.info(f"Adding placeholder for missing image")
            images.append(self.get_image_or_placeholder(
                None, 
                "damage",
                size=(placeholder_width, placeholder_height),
                corner_radius=30
            ))

        # Create the top row with first two images
        top_row = Table(
            [[
                images[0],  # First image
                Spacer(spacing, spacing),
                images[1]   # Second image
            ]],
            colWidths=[placeholder_width, spacing, placeholder_width],
            style=TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                ('TOPPADDING', (0, 0), (-1, -1), 0),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
            ])
        )
        
        # Create the bottom row with remaining images
        bottom_row = Table(
            [[
                images[2],  # Third image
                Spacer(spacing, spacing),
                images[3]   # Fourth image
            ]],
            colWidths=[placeholder_width, spacing, placeholder_width],
            style=TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                ('TOPPADDING', (0, 0), (-1, -1), 0),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
            ])
        )
        
        # Create a container table to center the grid on the page
        grid_container = Table(
            [[top_row], [Spacer(1, spacing)], [bottom_row]],
            style=TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('LEFTPADDING', (0, 0), (-1, -1), 25),  # Add left margin to center with table
                ('RIGHTPADDING', (0, 0), (-1, -1), 25),  # Add right margin to center with table
                ('TOPPADDING', (0, 0), (-1, -1), 0),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
            ])
        )
        
        # Add some space before the grid
        story.append(Spacer(1, 15))
        
        # Add the centered grid container
        story.append(grid_container)
        
        # Add some space after the grid
        story.append(Spacer(1, 15))

    def _create_consistency_check_section(self, story, data):
        story.append(Paragraph("Vehicle Consistency Check", self.custom_styles['SectionHeader']))
        consistency_check = data.get('Vehicle Consistency Check', {})
        
        # Create a style for the reason text that handles wrapping
        reason_style = ParagraphStyle(
            'Reason',
            parent=self.stylesheet['Normal'],
            fontSize=10,
            wordWrap='CJK',
            alignment=0
        )
        
        # Handle Same Vehicle Detected value
        same_vehicle_value = consistency_check.get('Same Vehicle Detected', 'No')
        if isinstance(same_vehicle_value, bool):
            same_vehicle_display = 'Yes' if same_vehicle_value else 'No'
        elif isinstance(same_vehicle_value, (int, float)):
            same_vehicle_display = 'Yes' if same_vehicle_value == 1 else 'No'
        else:
            same_vehicle_display = str(same_vehicle_value)
        
        consistency_data = [
            ['Parameter', 'DETAILS'],
            ['Same Vehicle Detected', same_vehicle_display],
            ['Reason', Paragraph(consistency_check.get('Reason', 'N/A'), reason_style)]
        ]
        
        consistency_table = Table(
            consistency_data,
            colWidths=[3*inch, 4*inch],  # Adjusted for full width
            style=TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.GRAY_BG),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('TOPPADDING', (0, 0), (-1, -1), 2),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
                ('LEFTPADDING', (0, 0), (-1, -1), 4),
                ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ])
        )
        story.append(consistency_table)
        story.append(Spacer(1, 12))

    def _get_cell_style(self, alignment=0):
        """Get cell style with proper word wrapping
        alignment: 0=left, 1=center, 2=right"""
        return ParagraphStyle(
            'CellStyle',
            parent=self.stylesheet['Normal'],
            fontSize=8,
            wordWrap='CJK',
            alignment=alignment
        )

    def _format_value(self, value, align_right=False, is_boolean=False):
        """Format a value for display in a table cell"""
        # Return empty string for None, empty values, or zero
        if value is None or value == "" or value == 0:
            return Paragraph("", self._get_cell_style())
            
        if is_boolean:
            # Handle boolean values
            formatted = "Yes" if value else "No"
            return Paragraph(formatted, self._get_cell_style())
        elif isinstance(value, (int, float)):
            # Skip zero values
            if value == 0:
                return Paragraph("", self._get_cell_style())
            # Format numbers
            if align_right:
                formatted = "Rs. {:,}".format(value)
            else:
                formatted = "{:,}".format(value)
            return Paragraph(formatted, self._get_cell_style(alignment=2 if align_right else 0))
        elif isinstance(value, bool):
            # Handle boolean values
            formatted = "Yes" if value else "No"
            return Paragraph(formatted, self._get_cell_style())
        elif isinstance(value, list):
            # Handle list values
            if not value:  # Return empty string for empty lists
                return Paragraph("", self._get_cell_style())
            if all(isinstance(item, dict) for item in value):
                # For list of dictionaries (e.g., market quotes), format each dict
                formatted_items = []
                for item in value:
                    if 'Dealer' in item and 'Value' in item:
                        if item['Value'] == 0:  # Skip zero values
                            continue
                        formatted_items.append(f"{item['Dealer']}: Rs. {item['Value']:,}")
                    else:
                        # For other dictionary items, format key-value pairs
                        item_parts = []
                        for k, v in item.items():
                            if isinstance(v, bool):
                                v = "Yes" if v else "No"
                            elif v == 0:  # Skip zero values
                                continue
                            item_parts.append(f"{k}: {v}")
                        if item_parts:
                            formatted_items.append(", ".join(item_parts))
                formatted = "\n".join(formatted_items)
            else:
                # For simple lists, join with commas, excluding zero values
                formatted = ", ".join(str(item) for item in value if item not in [0, "0", None, ""])
            return Paragraph(formatted or "", self._get_cell_style())
        elif isinstance(value, dict):
            # Handle dictionary values
            if not value:  # Return empty string for empty dictionaries
                return Paragraph("", self._get_cell_style())
            if 'Dealer' in value and 'Value' in value:
                # Special handling for market quote dictionaries
                if value['Value'] == 0:  # Skip zero values
                    return Paragraph("", self._get_cell_style())
                formatted = f"{value['Dealer']}: Rs. {value['Value']:,}"
            elif 'Observation' in value or 'Recommendation' in value:
                # Return the raw dictionary for observation/recommendation pairs
                return value
            else:
                # For other dictionaries, format each key-value pair
                formatted_pairs = []
                for k, v in value.items():
                    if isinstance(v, bool):
                        formatted_pairs.append(f"{k}: {'Yes' if v else 'No'}")
                    elif isinstance(v, (int, float)):
                        if v == 0:  # Skip zero values
                            continue
                        if any(word in k.lower() for word in ['cost', 'price', 'value']):
                            formatted_pairs.append(f"{k}: Rs. {v:,}")
                        else:
                            formatted_pairs.append(f"{k}: {v}")
                    elif v:  # Only add non-empty values
                        formatted_pairs.append(f"{k}: {v}")
                formatted = "\n".join(formatted_pairs)
            return Paragraph(formatted or "", self._get_cell_style())
        elif str(value).strip() in ["0", "0.0"]:
            # Handle string representations of zero
            return Paragraph("", self._get_cell_style())
        else:
            # Convert to string and wrap in Paragraph, excluding "0" strings
            value_str = str(value).strip()
            if value_str and value_str != "0":
                return Paragraph(value_str, self._get_cell_style())
            return Paragraph("", self._get_cell_style())

    def _create_section_with_image(self, story, title, data, image_url=None):
        """Create a section with a table and an optional image"""
        # Create section header with consistent spacing
        header = Paragraph(title, ParagraphStyle(
            'SectionHeader',
            parent=self.stylesheet['Normal'],
            fontName='Helvetica-Bold',
            fontSize=10,
            textColor=colors.black,
            spaceBefore=12,
            spaceAfter=6,
            leading=12,
            leftIndent=15,
            firstLineIndent=0,
            alignment=0
        ))
        story.append(header)
        
        # Convert data to table format
        table_data = [['Type', 'Description']]
        
        if title == 'Stickers and Signs Observed':
            # Handle stickers and signs format
            for sticker_type, description in data.items():
                description_text = description if description else "Not visible"
                table_data.append([
                    Paragraph(str(sticker_type), self._get_cell_style()),
                    Paragraph(description_text, self._get_cell_style())
                ])
        else:
            # Handle other sections
            for key, value in data.items():
                formatted_value = self._format_value(value)
                table_data.append([
                    Paragraph(str(key), self._get_cell_style()),
                    formatted_value
                ])
        
        # Create the data table with adjusted width
        if len(table_data) > 1:
            data_table = Table(
                table_data,
                colWidths=[2*inch, 3*inch],
                style=self._get_table_style(has_money=False, num_rows=len(table_data))
            )
            
            # Create image with consistent size and rounded corners
            image_width = 150
            image_height = 150
            
            # Process image with rounded corners
            try:
                if image_url:
                    response = requests.get(image_url, timeout=30, verify=False)
                    response.raise_for_status()
                    img_data = BytesIO(response.content)
                    
                    # Load and process with PIL
                    pil_img = PILImage.open(img_data)
                    if pil_img.mode not in ('RGB', 'RGBA'):
                        pil_img = pil_img.convert('RGB')
                    
                    # Resize maintaining aspect ratio
                    aspect = float(pil_img.size[0]) / float(pil_img.size[1])
                    if aspect > 1:
                        new_width = image_width
                        new_height = int(new_width / aspect)
                    else:
                        new_height = image_height
                        new_width = int(new_height * aspect)
                    
                    pil_img = pil_img.resize((new_width, new_height), PILImage.Resampling.LANCZOS)
                    
                    # Add rounded corners
                    rounded_img = self._create_rounded_image(pil_img, corner_radius=8)
                    
                    # Save to BytesIO
                    output_buffer = BytesIO()
                    rounded_img.save(output_buffer, format='PNG')
                    output_buffer.seek(0)
                    
                    # Create ReportLab image
                    img = Image(output_buffer)
                    img.drawWidth = new_width
                    img.drawHeight = new_height
                else:
                    img = self._create_image_placeholder(width=image_width, height=image_height)
            except Exception as e:
                logging.error(f"Error processing image: {str(e)}")
                img = self._create_image_placeholder(width=image_width, height=image_height)
            
            # Create content table with consistent spacing and alignment
            content_table = Table(
                [[data_table, Spacer(0.3*inch, 0.3*inch), img]],
                colWidths=[5*inch, 0.3*inch, 1.7*inch],
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 15),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                ])
            )
            
            # Wrap in another table to control overall alignment
            aligned_table = Table(
                [[content_table]],
                style=TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 0),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                    ('TOPPADDING', (0, 0), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                ])
            )
            story.append(aligned_table)
            story.append(Spacer(1, 12))

    def generate_report(self, data, output_dir, image_urls=None):
        """Generate a PDF report from the analysis data
        
        Args:
            data (dict): The analysis data
            output_dir (str): Directory to save the PDF
            image_urls (dict/list): Either a dict with order_id and image_urls or a list of URLs
        """
        try:
            # Extract image URLs from payload if provided as dict
            order_id = None
            if isinstance(image_urls, dict):
                logging.info(f"Processing payload with order_id: {image_urls.get('order_id')}")
                order_id = image_urls.get('order_id')
                image_urls = image_urls.get('image_urls', [])
            elif image_urls is None:
                image_urls = []
                
            logging.info(f"Processing {len(image_urls)} images for report")
            
            # Get the actual data from the structure
            report_data = data.get('data', {})
            
            # Create story (content)
            story = []
            self._create_header(story)
            
            # Process each top-level key in the JSON
            for section_key, section_data in report_data.items():
                # Skip empty sections
                if not section_data:
                    continue
                    
                # Add page break before Damage Analysis section
                if 'damage' in section_key.lower():
                    story.append(PageBreak())
                
                # Handle sections that need images
                if section_key in ['Vehicle Dashboard and Condition', 'Stickers and Signs Observed']:
                    # Get the appropriate image URL for this section
                    section_image = None
                    if image_urls:
                        if section_key == 'Vehicle Dashboard and Condition' and len(image_urls) > 0:
                            section_image = image_urls[0]  # Use first image for dashboard
                        elif section_key == 'Stickers and Signs Observed' and len(image_urls) > 1:
                            section_image = image_urls[1]  # Use second image for stickers
                    
                    self._create_section_with_image(story, section_key, section_data, section_image)
                    continue
                
                # Handle other sections normally
                # Add consistent spacing before section header
                story.append(Spacer(1, 12))
                story.append(Paragraph(section_key, self.custom_styles['SectionHeader']))
                story.append(Spacer(1, 6))
                
                if isinstance(section_data, dict):
                    # Check if this is a damage analysis section
                    has_damage_format = any(
                        isinstance(v, dict) and ('Observation' in v or 'Recommendation' in v)
                        for v in section_data.values()
                    )
                    
                    if has_damage_format:
                        # Create damage analysis table with three columns
                        table_data = [['Component', 'OBSERVATION', 'RECOMMENDATION']]
                        for component, details in section_data.items():
                            if isinstance(details, dict):
                                table_data.append([
                                    Paragraph(component, self._get_cell_style()),
                                    Paragraph(details.get('Observation', 'N/A'), self._get_cell_style()),
                                    Paragraph(details.get('Recommendation', 'N/A'), self._get_cell_style())
                                ])
                        if len(table_data) > 1:
                            table = Table(
                                table_data,
                                colWidths=[2.3*inch, 2.3*inch, 2.4*inch],
                                style=self._get_table_style(has_money=False, num_rows=len(table_data))
                            )
                            story.append(table)
                    else:
                        # Standard key-value pairs
                        table_data = [['Parameter', 'DETAILS']]
                        for key, value in section_data.items():
                            formatted_value = self._format_value(value)
                            table_data.append([
                                Paragraph(str(key), self._get_cell_style()),
                                formatted_value
                            ])
                        
                        if len(table_data) > 1:
                            table = Table(
                                table_data,
                                colWidths=[3*inch, 4*inch],
                                style=self._get_table_style(has_money=False, num_rows=len(table_data))
                            )
                            story.append(table)
                
                story.append(Spacer(1, 12))
                
                # Add image placeholders grid after Vehicle Consistency Check section
                if 'vehicle consistency check' in section_key.lower():
                    logging.info(f"Adding image grid with {len(image_urls)} images")
                    self._create_image_placeholders_grid(story, image_urls)
            
            # Generate the PDF with timestamp and order_id
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"vehicle_damage_report_{timestamp}"
            if order_id:
                filename += f"_order_{order_id}"
            filename += ".pdf"
            
            filepath = os.path.join(output_dir, filename)
            doc = SimpleDocTemplate(
                filepath,
                pagesize=A4,
                rightMargin=25,
                leftMargin=25,
                topMargin=25,
                bottomMargin=45
            )
            
            doc.build(story, onFirstPage=self._add_page_number, onLaterPages=self._add_page_number)
            logging.info(f"Generated PDF report: {filepath}")
            return filepath
            
        except Exception as e:
            logging.error(f"Error generating PDF report: {str(e)}")
            raise

    def _get_table_style(self, has_money=False, num_rows=0):
        """Get consistent table styling
        has_money: True if the table contains monetary values (will right-align the last column)
        num_rows: Total number of rows in the table (including header)"""
        style = [
            ('BACKGROUND', (0, 0), (-1, 0), self.HEADER_BG),  # Header row background (yellow)
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 15),  # Match heading indentation
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            # Add visible border between headings (keep grey separator)
            ('LINEBEFORE', (1, 0), (1, 0), 0.5, colors.HexColor('#B0B0B0')),
            # Add yellow border around the heading row
            ('BOX', (0, 0), (-1, 0), 1.0, self.HEADER_BG),
            # Add grid lines for all other rows
            ('GRID', (0, 1), (-1, -1), 0.3, colors.HexColor('#B0B0B0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]
        
        # Add alternating row colors for data rows
        if num_rows > 1:  # Only if we have data rows
            for i in range(1, num_rows):
                if i % 2 == 1:  # Odd rows (1, 3, 5, etc.)
                    style.append(('BACKGROUND', (0, i), (-1, i), self.GRAY_BG))
        
        if has_money:
            style.append(('ALIGN', (-1, 1), (-1, -1), 'RIGHT'))
            
        return TableStyle(style)

    def _add_page_number(self, canvas, doc):
        canvas.saveState()
        line_y = 0.9 * inch  # Position above the footer
        canvas.setStrokeColor(colors.HexColor('#B0B0B0'))   # Light gray color
        canvas.setLineWidth(0.5)
        canvas.setDash(3, 3) 
        canvas.line(doc.leftMargin, line_y, doc.width + doc.leftMargin, line_y)
        # Create concise footer table
        footer_table = Table(
            [[
                # Company info in 3 lines
                Table(
                    [[
                        Paragraph(
                            "Sundaravijayam Automobile Services Private Limited",
                            ParagraphStyle('FooterCompany',
                                         parent=self.stylesheet['Normal'],
                                         fontSize=8,
                                         fontName='Helvetica-Bold')
                        )
                    ],
                    [
                        Paragraph(
                            "839/2, 24th Main Rd, Behind Thirumala Theatre, 1st Sector, HSR Layout, Bengaluru, Karnataka 560102",
                            ParagraphStyle('FooterAddress',
                                         parent=self.stylesheet['Normal'],
                                         fontSize=8,
                                         fontName='Helvetica',
                                         textColor=colors.gray)
                        )
                    ],
                    [
                        Paragraph(
                            '<link href="https://www.readyassist.in">www.readyassist.in</link>',
                            ParagraphStyle('FooterLink',
                                         parent=self.stylesheet['Normal'],
                                         fontSize=8,
                                         textColor=colors.blue,
                                         fontName='Helvetica')
                        )
                    ]],
                    style=TableStyle([
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                        ('TOPPADDING', (0, 0), (-1, -1), 0),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
                    ])
                ),
                Paragraph(
                    f"Page {canvas.getPageNumber()} of {doc.page}",
                    ParagraphStyle('PageNumber',
                                 parent=self.stylesheet['Normal'],
                                 fontSize=8,
                                 fontName='Helvetica',
                                 alignment=2)  # Right alignment
                )
            ]],
            colWidths=[5*inch, 2*inch],
            style=TableStyle([
                ('ALIGN', (0, 0), (0, 0), 'LEFT'),
                ('ALIGN', (-1, -1), (-1, -1), 'RIGHT'),
                ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
                ('LEFTPADDING', (0, 0), (-1, -1), 30),
                ('RIGHTPADDING', (0, 0), (-1, -1), 30),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
            ])
        )
        
        # Position footer at bottom of page
        footer_table.wrapOn(canvas, doc.width, doc.bottomMargin)
        footer_table.drawOn(canvas, 0, doc.bottomMargin - 40)  # Adjusted position
        canvas.restoreState()
        