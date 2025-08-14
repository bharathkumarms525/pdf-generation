from fastapi import APIRouter, Request, Form, UploadFile, File, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from app.services.analysis_service import AnalysisService
from app.config.settings import UPLOAD_DIR, REPORTS_DIR
from app.models.vehicle_damage import VehicleDamageRequest
from services.pdf_report_generator import VehicleDamageReportGenerator
from pathlib import Path
import logging
import os

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@router.post("/analyze/text")
async def analyze_text(text: str = Form(...)):
    try:
        result = await AnalysisService.analyze_text(text)
        return JSONResponse(content=result)
    except Exception as e:
        logging.error(f"Error in text analysis endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/analyze/image")
async def analyze_image(image: UploadFile = File(...)):
    try:
        image_data = await image.read()
        result = await AnalysisService.analyze_image(image_data)
        return JSONResponse(content=result)
    except Exception as e:
        logging.error(f"Error in image analysis endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/analyze/pdf")
async def analyze_pdf(pdf: UploadFile = File(...)):
    try:
        pdf_data = await pdf.read()
        result = await AnalysisService.analyze_pdf(pdf_data)
        return JSONResponse(content=result)
    except Exception as e:
        logging.error(f"Error in PDF analysis endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/analyze/webpage")
async def analyze_webpage(url: str = Form(...)):
    try:
        result = await AnalysisService.analyze_webpage(url)
        return JSONResponse(content=result)
    except Exception as e:
        logging.error(f"Error in webpage analysis endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/analyze/vehicle-damage")
async def analyze_vehicle_damage(request: VehicleDamageRequest):
    """
    Analyze vehicle damage from image URLs and generate PDF report
    
    Example request body:
    {
        "order_id": "ORDER123",
        "image_urls": [
            "https://example.com/image1.jpg",
            "https://example.com/image2.jpg"
        ]
    }
    """
    try:
        # Get analysis result
        result = await AnalysisService.analyze_vehicle_damage(request)
        
        # Generate PDF report
        report_generator = VehicleDamageReportGenerator()
        pdf_path = report_generator.generate_report(result, str(REPORTS_DIR))
        
        # Get the relative path for the PDF
        pdf_filename = os.path.basename(pdf_path)
        
        # Log the generated PDF path
        logging.info(f"Generated PDF report at: {pdf_path}")
        
        # Verify the PDF exists
        if not os.path.exists(pdf_path):
            raise HTTPException(status_code=500, detail="Failed to generate PDF report")
        
        return JSONResponse(content={
            "success": True,
            "message": "Analysis completed successfully",
            "order_id": request.order_id,
            "analysis": result,
            "pdf_report": {
                "filename": pdf_filename,
                "path": pdf_path,
                "url": f"/static/reports/{pdf_filename}"
            }
        })
        
    except Exception as e:
        logging.error(f"Error in vehicle damage analysis endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) 