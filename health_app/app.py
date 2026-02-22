from flask import Flask, render_template, Response, jsonify, request, send_file
from camera import VideoCamera
from fpdf import FPDF
from datetime import datetime
import os

app = Flask(__name__)

# Initialize the global camera object
video_camera = VideoCamera()

def gen(camera):
    """Generator function that yields video frames."""
    while True:
        frame = camera.get_frame()
        if frame:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n\r\n')

@app.route('/')
def index():
    """Renders the main dashboard."""
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    """Route for the video stream."""
    return Response(gen(video_camera), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/start_scan', methods=['POST'])
def start_scan():
    """API endpoint to trigger the scan process."""
    data = request.json
    age = data.get('age', 30)
    weight = data.get('weight', 70)
    video_camera.start_scan(age, weight)
    return jsonify({"status": "started", "message": "Scan initiated successfully"})

@app.route('/get_vitals')
def get_vitals():
    """API endpoint for frontend polling with enhanced data."""
    vitals_data = video_camera.get_vitals_data()
    return jsonify(vitals_data)

# --- Enhanced PDF Generation Class ---
class HealthReportPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=15)
        self.set_title("MediScan AI - Health Assessment Report")
        
    def header(self):
        # Logo and header background
        self.set_fill_color(59, 130, 246)  # Blue background
        self.rect(0, 0, 210, 30, 'F')
        
        # Title
        self.set_font('Arial', 'B', 20)
        self.set_text_color(255, 255, 255)
        self.cell(0, 10, 'MediScan AI Health Report', 0, 1, 'C')
        
        # Subtitle
        self.set_font('Arial', 'I', 10)
        self.cell(0, 5, 'AI-Powered Non-Contact Health Monitoring', 0, 1, 'C')
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f'Page {self.page_no()} - Generated on {datetime.now().strftime("%Y-%m-%d at %H:%M")}', 0, 0, 'C')

    def chapter_title(self, title):
        self.set_font('Arial', 'B', 14)
        self.set_fill_color(240, 240, 240)
        self.set_text_color(59, 130, 246)
        self.cell(0, 10, title, 0, 1, 'L', 1)
        self.ln(4)

    def vital_card(self, metric, value, unit, status, note=""):
        self.set_font('Arial', 'B', 12)
        self.set_text_color(0, 0, 0)
        self.cell(60, 8, f"{metric}:", 0, 0)
        
        self.set_font('Arial', 'B', 12)
        self.set_text_color(59, 130, 246)
        self.cell(40, 8, f"{value} {unit}", 0, 0)
        
        # Status with color coding
        status_color = self.get_status_color(status)
        self.set_text_color(*status_color)
        self.cell(50, 8, status, 0, 1)
        
        if note:
            self.set_font('Arial', 'I', 9)
            self.set_text_color(128, 128, 128)
            self.cell(0, 6, note, 0, 1)
        self.ln(2)

    def get_status_color(self, status):
        if "Normal" in status:
            return (34, 197, 94)  # Green
        elif "High" in status or "Low" in status:
            return (245, 158, 11)  # Amber
        else:
            return (239, 68, 68)   # Red

@app.route('/download_report')
def download_report():
    """Generates and downloads an enhanced PDF report."""
    
    def sanitize_text(text):
        """Remove or replace problematic Unicode characters."""
        if not text:
            return ""
        # Replace common problematic Unicode characters with ASCII equivalents
        replacements = {
            '\u2013': '-',  # en dash
            '\u2014': '-',  # em dash
            '\u2018': "'",  # left single quotation mark
            '\u2019': "'",  # right single quotation mark
            '\u201c': '"',  # left double quotation mark
            '\u201d': '"',  # right double quotation mark
            '\u2022': '*',  # bullet
            '\u2026': '...', # ellipsis
            '\u0822': '',   # remove the problematic character
        }
        
        # Apply replacements
        for char, replacement in replacements.items():
            text = text.replace(char, replacement)
        
        # Remove any other non-ASCII characters
        text = text.encode('ascii', 'ignore').decode('ascii')
        
        return text

    pdf = HealthReportPDF()
    pdf.add_page()
    
    # 1. Patient Information Section
    pdf.chapter_title("Patient Information")
    pdf.set_font("Arial", size=11)
    
    pdf.set_font('Arial', 'B', 11)
    pdf.cell(40, 8, "Report Date:", 0, 0)
    pdf.set_font('Arial', '', 11)
    pdf.cell(0, 8, sanitize_text(datetime.now().strftime('%B %d, %Y at %H:%M')), 0, 1)
    
    pdf.set_font('Arial', 'B', 11)
    pdf.cell(40, 8, "Patient Age:", 0, 0)
    pdf.set_font('Arial', '', 11)
    pdf.cell(0, 8, f"{video_camera.user_age} years", 0, 1)
    
    pdf.set_font('Arial', 'B', 11)
    pdf.cell(40, 8, "Patient Weight:", 0, 0)
    pdf.set_font('Arial', '', 11)
    pdf.cell(0, 8, f"{video_camera.user_weight} kg", 0, 1)
    
    pdf.set_font('Arial', 'B', 11)
    pdf.cell(40, 8, "Scan Quality:", 0, 0)
    pdf.set_font('Arial', '', 11)
    scan_quality = video_camera.scan_quality
    quality_text = "Excellent" if scan_quality > 80 else "Good" if scan_quality > 60 else "Fair"
    pdf.cell(0, 8, f"{quality_text} ({scan_quality}%)", 0, 1)
    
    pdf.ln(10)
    
    # 2. Vital Signs Section
    pdf.chapter_title("Vital Signs Analysis")
    
    bpm = int(video_camera.bpm)
    spo2 = round(video_camera.spo2, 1)
    sys = video_camera.bp_sys
    dia = video_camera.bp_dia
    
    # Heart Rate Analysis
    hr_status = "Normal"
    hr_note = ""
    if bpm > 100: 
        hr_status = "Elevated"
        hr_note = "Consider reducing caffeine intake and managing stress"
    elif bpm < 60:
        hr_status = "Below Average"
        hr_note = "Normal for athletes, otherwise consult physician"
    else:
        hr_note = "Within healthy resting range"
    
    pdf.vital_card("Heart Rate", bpm, "BPM", hr_status, sanitize_text(hr_note))
    
    # SpO2 Analysis
    spo2_status = "Normal"
    spo2_note = ""
    if spo2 < 95:
        spo2_status = "Slightly Low"
        spo2_note = "Practice deep breathing exercises"
    elif spo2 < 90:
        spo2_status = "Low - Seek Medical Advice"
        spo2_note = "Consult healthcare provider immediately"
    else:
        spo2_note = "Excellent oxygen saturation level"
    
    pdf.vital_card("Oxygen Saturation", spo2, "%", spo2_status, sanitize_text(spo2_note))
    
    # Blood Pressure Analysis
    bp_status = "Normal"
    bp_note = ""
    if sys > 130 or dia > 85:
        bp_status = "Elevated"
        bp_note = "Monitor regularly and reduce sodium intake"
    elif sys < 90 or dia < 60:
        bp_status = "Low"
        bp_note = "Ensure proper hydration and nutrition"
    else:
        bp_note = "Within optimal range"
    
    pdf.vital_card("Blood Pressure", f"{sys}/{dia}", "mmHg", bp_status, sanitize_text(bp_note))
    
    pdf.ln(10)
    
    # 3. Detailed Analysis Section
    pdf.chapter_title("Comprehensive Analysis")
    pdf.set_font("Arial", size=11)
    
    analysis_text = []
    
    # Heart Rate Analysis
    if bpm > 100:
        analysis_text.append("• Heart rate indicates possible tachycardia. Consider stress reduction techniques and regular exercise.")
    elif bpm < 60:
        analysis_text.append("• Heart rate is below average. This can be normal for athletes but may warrant monitoring.")
    else:
        analysis_text.append("• Heart rate is within normal resting range, indicating good cardiovascular health.")
    
    # SpO2 Analysis
    if spo2 >= 97:
        analysis_text.append("• Oxygen saturation is excellent, indicating efficient respiratory function.")
    elif spo2 >= 95:
        analysis_text.append("• Oxygen saturation is good. Maintain healthy breathing patterns.")
    else:
        analysis_text.append("• Oxygen levels are lower than optimal. Consider checking room ventilation.")
    
    # Blood Pressure Analysis
    if 120 <= sys <= 130 and 80 <= dia <= 85:
        analysis_text.append("• Blood pressure is in the normal to high-normal range. Regular monitoring recommended.")
    elif sys < 120 and dia < 80:
        analysis_text.append("• Blood pressure is optimal. Continue healthy lifestyle habits.")
    else:
        analysis_text.append("• Blood pressure readings suggest lifestyle modifications may be beneficial.")
    
    # Overall Assessment
    normal_count = sum([1 for status in [hr_status, spo2_status, bp_status] if "Normal" in status])
    if normal_count == 3:
        analysis_text.append("\nOVERALL ASSESSMENT: All vital signs are within healthy ranges. Maintain current lifestyle.")
    elif normal_count >= 2:
        analysis_text.append("\nOVERALL ASSESSMENT: Most vitals are normal. Address the noted areas for improvement.")
    else:
        analysis_text.append("\nOVERALL ASSESSMENT: Multiple vitals require attention. Consider consulting a healthcare provider.")
    
    for line in analysis_text:
        pdf.multi_cell(0, 6, sanitize_text(line))
    
    pdf.ln(10)
    
    # 4. Recommendations Section
    pdf.chapter_title("Health Recommendations")
    pdf.set_font("Arial", size=11)
    
    recommendations = [
        "• Maintain regular physical activity (30 minutes daily)",
        "• Follow a balanced diet rich in fruits and vegetables",
        "• Stay hydrated with 8-10 glasses of water daily",
        "• Practice stress management techniques (meditation, yoga)",
        "• Ensure 7-9 hours of quality sleep each night",
        "• Limit alcohol consumption and avoid smoking",
        "• Monitor vitals regularly for trends",
        "• Consult healthcare provider for persistent abnormalities"
    ]
    
    for rec in recommendations:
        pdf.cell(10, 6, "", 0, 0)  # Indentation
        pdf.multi_cell(0, 6, sanitize_text(rec))
    
    pdf.ln(5)
    
    # 5. Disclaimer
    pdf.set_font("Arial", 'I', 8)
    pdf.set_text_color(128, 128, 128)
    disclaimer = "Disclaimer: This report is generated by AI analysis and is for informational purposes only. " \
                "It is not a substitute for professional medical advice, diagnosis, or treatment. " \
                "Always seek the advice of your physician or other qualified health provider with any questions " \
                "you may have regarding a medical condition."
    pdf.multi_cell(0, 4, sanitize_text(disclaimer))
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"MediScan_Report_{timestamp}.pdf"
    
    # Save and return file
    try:
        pdf.output(filename)
        
        return send_file(
            filename, 
            as_attachment=True,
            download_name=filename,
            mimetype='application/pdf'
        )
    except Exception as e:
        print(f"PDF generation error: {e}")
        return jsonify({"error": "Failed to generate PDF report"}), 500
    finally:
        # Clean up the file after sending
        if os.path.exists(filename):
            try:
                os.remove(filename)
            except:
                pass  # Ignore cleanup errors

@app.route('/system_status')
def system_status():
    """API endpoint to check system and camera status."""
    return jsonify({
        "camera_available": video_camera.video.isOpened(),
        "system_time": datetime.now().isoformat(),
        "scan_in_progress": video_camera.is_scanning,
        "face_detected": video_camera.face_detected
    })

if __name__ == '__main__':
    # Run the server on localhost port 5000
    print("Starting MediScan AI Server...")
    print("Access the application at: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)