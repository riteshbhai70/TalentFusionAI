import os
import json
import smtplib
from email.message import EmailMessage
import mysql.connector
from flask import Flask, render_template, jsonify, request, redirect, url_for
from werkzeug.utils import secure_filename
import PyPDF2
import google.generativeai as genai

app = Flask(__name__)
app.config['SECRET_KEY'] = 'kjbadcncndhbfhebdqfor-talent-fusion'


DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'ritesh123', # Change to your MySQL password
    'database': 'talentfusion_db'
}

UPLOAD_FOLDER = 'uploads/resumes'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
# Create the directory if it doesn't exist to prevent errors
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# --- SMTP Email Configuration ---
# Use an app-specific password for Gmail if 2FA is enabled
SMTP_SERVER = 'smtp.gmail.com'
SMTP_PORT = 587
SMTP_USER = '' #enter your email
SMTP_PASSWORD = '' #enter ur password

# --- Gemini API Configuration ---
# Store your API key in an environment variable for safety
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
genai.configure(api_key=GEMINI_API_KEY)


# ====================================================================
# --- 2. HELPER FUNCTIONS (DB, AI, EMAIL) ---
# ====================================================================

def get_db_connection():
    """Establishes a connection to the MySQL database."""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except mysql.connector.Error as err:
        print(f"Database Connection Error: {err}")
        return None

# def analyze_resume_with_gemini(resume_text: str):
#     """
#     Analyzes resume text using the Gemini API.
#     This is a MOCKED function. Replace with a real API call.
#     """
#     print("--- MOCK AI ANALYSIS: Simulating Gemini API call. ---")
#     # In a real scenario, you would parse the resume text from a file (PDF, DOCX)
#     # and send it to the Gemini API.
    
#     # Example of a real Gemini API call structure:
#     # model = genai.GenerativeModel('gemini-pro')
#     # prompt = f"""
#     # Analyze the following resume and return a JSON object with the following structure:
#     # "summary": "A brief summary of the candidate's profile.",
#     # "skills": ["skill1", "skill2"],
#     # "strengths": ["strength1", "strength2"],
#     # "skill_gaps": ["gap1", "gap2"]
#     #
#     # Resume Text:
#     # {resume_text}
#     # """
#     # response = model.generate_content(prompt)
#     # return json.loads(response.text)
    
#     # Returning a mock JSON response for demonstration
#     mock_response = {
#         "summary": "A highly experienced Senior Backend Engineer with 8+ years in cloud infrastructure and distributed systems. Proven ability to lead teams and improve system performance.",
#         "skills": ["AWS", "Python", "Docker", "Kubernetes", "Microservices", "Go"],
#         "strengths": ["Strong cloud architecture skills", "Leadership experience", "Excellent problem-solving"],
#         "skill_gaps": ["Limited ML experience", "No direct healthcare industry experience"]
#     }
#     return mock_response




# Replace the old analyze_resume_with_gemini function with this one

def analyze_resume_with_gemini(resume_text: str):
    """
    Analyzes resume text using the REAL Gemini API to extract structured data.
    """
    if not GEMINI_API_KEY:
        print("--- WARNING: GEMINI_API_KEY not set. Returning mock data. ---")
        return {
            "name": "Mock Candidate", "email": "mock@email.com", "phone": "123-456-7890",
            "summary": "This is a mock summary because the Gemini API key is not configured.",
            "skills": ["Skill A", "Skill B"], "score": 75
        }

    print("--- Calling Real Gemini API for analysis. ---")
    model = genai.GenerativeModel('gemini-pro')
    
    # This prompt instructs the AI to act as an HR assistant and return a specific JSON structure
    prompt = f"""
    You are an expert HR assistant. Analyze the following resume text and extract the information as a clean JSON object.
    The JSON object must have these exact keys: "name", "email", "phone", "summary", "skills", and "score".

    - "name": The candidate's full name.
    - "email": The candidate's email address.
    - "phone": The candidate's phone number.
    - "summary": A 2-3 sentence professional summary of the candidate.
    - "skills": A Python list of the top 5-7 most relevant technical skills.
    - "score": An integer between 0 and 100 representing how qualified the candidate is for a general technical role.

    If a field is not found, return an empty string "" for that key (or 0 for the score). Do not include any text before or after the JSON object.

    Resume Text:
    ---
    {resume_text}
    ---
    """
    
    try:
        response = model.generate_content(prompt)
        # Clean up the response to ensure it's valid JSON
        cleaned_json_string = response.text.strip().replace('```json', '').replace('```', '')
        return json.loads(cleaned_json_string)
    except Exception as e:
        print(f"Error calling Gemini API or parsing JSON: {e}")
        # Return a default structure on error
        return {
            "name": "Error Parsing Resume", "email": "", "phone": "",
            "summary": "Could not analyze the resume due to an error.",
            "skills": [], "score": 0
        }


def send_support_email(name, user_email, message):
    """Sends a confirmation email to the user who submitted a support ticket."""
    if not SMTP_USER or 'your_email' in SMTP_USER:
        print("SMTP user not configured. Skipping email.")
        return False, "SMTP not configured."

    msg = EmailMessage()
    msg.set_content(f"Dear {name},\n\nThank you for contacting TalentFusion AI support.\n\nWe have received your message and will get back to you shortly.\n\nYour message:\n---\n{message}\n---\n\nBest regards,\nThe TalentFusion AI Team")
    msg['Subject'] = 'Support Ticket Received'
    msg['From'] = SMTP_USER
    msg['To'] = user_email

    try:
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True, "Email sent successfully."
    except Exception as e:
        print(f"Error sending email: {e}")
        return False, str(e)


# ====================================================================
# --- 3. FLASK ROUTES FOR HTML PAGES ---
# ====================================================================

@app.route('/index.html')
@app.route('/')
def dashboard():
    # This route now just renders the template. Data is fetched by the frontend.
    return render_template('index.html', active_page='dashboard')

# @app.route('/jobs.html')
# def jobs():
#     conn = get_db_connection()
#     if not conn: return "Database connection failed"
#     cursor = conn.cursor(dictionary=True)
    
#     query = """
#     SELECT j.id, j.title, j.department, j.location, j.status, COUNT(c.id) as applicant_count
#     FROM jobs j
#     LEFT JOIN candidates c ON j.id = c.applied_for_job_id
#     GROUP BY j.id
#     ORDER BY j.created_at DESC
#     """
#     cursor.execute(query)
#     job_postings = cursor.fetchall()
    
#     cursor.close()
#     conn.close()
#     return render_template('jobs2.html', jobs=job_postings, active_page='jobs2')


@app.route('/jobs.html')
def jobs():
    conn = get_db_connection()
    if not conn: return "Database connection failed"
    cursor = conn.cursor(dictionary=True)
    
    # CORRECTED QUERY: The asterisks (**) have been removed from the GROUP BY line.
    query = """
    SELECT 
        j.id, 
        j.title, 
        j.department, 
        j.location, 
        j.status, 
        COUNT(c.id) as applicant_count
    FROM jobs j
    LEFT JOIN candidates c ON j.id = c.applied_for_job_id
    GROUP BY j.id, j.title, j.department, j.location, j.status
    ORDER BY j.created_at DESC
    """
    cursor.execute(query)
    job_postings = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template('jobs2.html', jobs=job_postings, active_page='jobs2')





# (Add these routes to your existing app.py file)

@app.route('/api/jobs/create', methods=['POST'])
def create_job():
    """API endpoint to create a new job posting."""
    data = request.get_json()
    title = data.get('title')
    department = data.get('department')
    location = data.get('location')
    status = data.get('status')

    if not all([title, department, status]):
        return jsonify({'success': False, 'message': 'Missing required fields.'}), 400

    conn = get_db_connection()
    if not conn: return jsonify({'success': False, 'message': 'Database connection failed.'}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO jobs (title, department, location, status) VALUES (%s, %s, %s, %s)",
            (title, department, location, status)
        )
        conn.commit()
        return jsonify({'success': True, 'message': 'Job created successfully.'})
    except mysql.connector.Error as err:
        return jsonify({'success': False, 'message': f'Database Error: {err}'}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/jobs/<int:job_id>')
def get_job_details(job_id):
    """API endpoint to get details for a single job."""
    conn = get_db_connection()
    if not conn: return jsonify({'error': 'Database connection failed'}), 500
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM jobs WHERE id = %s", (job_id,))
    job = cursor.fetchone()
    cursor.close()
    conn.close()

    if job:
        return jsonify(job)
    return jsonify({'error': 'Job not found'}), 404

@app.route('/api/jobs/update/<int:job_id>', methods=['POST'])
def update_job(job_id):
    """API endpoint to update an existing job."""
    data = request.get_json()
    title = data.get('title')
    department = data.get('department')
    location = data.get('location')
    status = data.get('status')

    if not all([title, department, status]):
        return jsonify({'success': False, 'message': 'Missing required fields.'}), 400

    conn = get_db_connection()
    if not conn: return jsonify({'success': False, 'message': 'Database connection failed.'}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE jobs SET title=%s, department=%s, location=%s, status=%s WHERE id=%s",
            (title, department, location, status, job_id)
        )
        conn.commit()
        return jsonify({'success': True, 'message': 'Job updated successfully.'})
    except mysql.connector.Error as err:
        return jsonify({'success': False, 'message': f'Database Error: {err}'}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/api/jobs/delete/<int:job_id>', methods=['DELETE'])
def delete_job(job_id):
    """API endpoint to delete a job."""
    conn = get_db_connection()
    if not conn: return jsonify({'success': False, 'message': 'Database connection failed.'}), 500
    
    cursor = conn.cursor()
    try:
        # You might want to handle what happens to candidates for this job.
        # For now, we'll just delete the job.
        cursor.execute("DELETE FROM jobs WHERE id = %s", (job_id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Job deleted successfully.'})
    except mysql.connector.Error as err:
        # Handle cases where deletion is not possible (e.g., foreign key constraints)
        return jsonify({'success': False, 'message': f'Database Error: {err}'}), 500
    finally:
        cursor.close()
        conn.close()


# ... Add other page-rendering routes similarly ...
# @app.route('/candidates.html')
# def candidates():
#     return render_template('candidates.html', active_page='candidates')

# def parse_pdf_text(file_path):
#     """Extracts text content from a PDF file."""
#     try:
#         with open(file_path, 'rb') as f:
#             reader = PyPDF2.PdfReader(f)
#             text = ""
#             for page in reader.pages:
#                 text += page.extract_text()
#             return text
#     except Exception as e:
#         print(f"Error parsing PDF {file_path}: {e}")
#         return None

# --- FLASK ROUTES FOR HTML PAGES (Replace the old candidates route) ---

@app.route('/candidates.html')
def candidates():
    conn = get_db_connection()
    if not conn: return "Database connection failed"
    cursor = conn.cursor(dictionary=True)

    # Fetch all jobs to populate the filter dropdown
    cursor.execute("SELECT id, title FROM jobs ORDER BY title")
    jobs_list = cursor.fetchall()

    # Fetch all candidates with their applied job titles
    query = """
        SELECT c.id, c.name, j.title as job_title, c.ai_score, c.stage, c.applied_at
        FROM candidates c
        LEFT JOIN jobs j ON c.applied_for_job_id = j.id
        ORDER BY c.applied_at DESC
    """
    cursor.execute(query)
    candidates_list = cursor.fetchall()

    cursor.close()
    conn.close()
    
    # Pass both candidates and jobs to the template
    return render_template('candidates.html', 
                           candidates=candidates_list, 
                           jobs=jobs_list, 
                           active_page='candidates')


# --- API ENDPOINTS (Add this new route) ---

# @app.route('/api/candidates/upload', methods=['POST'])
# def upload_resume():
#     if 'resumes' not in request.files:
#         return jsonify({'success': False, 'message': 'No file part'}), 400
    
#     files = request.files.getlist('resumes')
#     job_id = request.form.get('jobId')

#     if not job_id:
#         return jsonify({'success': False, 'message': 'No job selected for assignment.'}), 400

#     processed_count = 0
#     for file in files:
#         if file.filename == '':
#             continue
#         if file and file.filename.endswith('.pdf'):
#             filename = secure_filename(file.filename)
#             filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
#             file.save(filepath)

#             # 1. Parse text from the PDF
#             resume_text = parse_pdf_text(filepath)
#             if not resume_text:
#                 continue # Skip if parsing fails

#             # 2. Analyze with AI (using our mock function)
#             ai_analysis = analyze_resume_with_gemini(resume_text)
            
#             # For this demo, we'll generate a random score and extract a mock name
#             import random
#             mock_name = os.path.splitext(filename)[0].replace("_", " ").title()
#             ai_score = random.randint(75, 98) # Mock score

#             # 3. Save to database
#             conn = get_db_connection()
#             cursor = conn.cursor()
#             try:
#                 cursor.execute(
#                     """INSERT INTO candidates (name, resume_path, applied_for_job_id, stage, ai_score, ai_summary) 
#                        VALUES (%s, %s, %s, %s, %s, %s)""",
#                     (mock_name, filepath, job_id, 'AI Reviewed', ai_score, json.dumps(ai_analysis))
#                 )
#                 conn.commit()
#                 processed_count += 1
#             except mysql.connector.Error as err:
#                 print(f"DB Error on upload: {err}")
#             finally:
#                 cursor.close()
#                 conn.close()

#     return jsonify({
#         'success': True, 
#         'message': f'Successfully processed {processed_count} of {len(files)} resumes.'
#     })


#uncomment 
@app.route('/api/candidates/upload', methods=['POST'])
def upload_resume():
    if 'resumes' not in request.files:
        return jsonify({'success': False, 'message': 'No file part'}), 400
    
    files = request.files.getlist('resumes')
    job_id = request.form.get('jobId')

    if not job_id:
        return jsonify({'success': False, 'message': 'No job selected for assignment.'}), 400

    processed_count = 0
    for file in files:
        if file.filename == '':
            continue
        if file and file.filename.endswith('.pdf'):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            # 1. Parse text from the PDF
            resume_text = parse_pdf_text(filepath)
            if not resume_text:
                continue

            # 2. Analyze with the REAL Gemini API
            ai_analysis = analyze_resume_with_gemini(resume_text)
            
            # --- FIX: Use the REAL data from the AI response ---
            # Remove the old mock name and random score lines
            candidate_name = ai_analysis.get('name', filename) # Use filename as a fallback
            ai_score = ai_analysis.get('score', 0)
            
            # The rest of the AI analysis is saved as a JSON object
            ai_summary_json = json.dumps(ai_analysis)

            # 3. Save the REAL data to the database
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute(
                    """INSERT INTO candidates (name, resume_path, applied_for_job_id, stage, ai_score, ai_summary) 
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (candidate_name, filepath, job_id, 'AI Reviewed', ai_score, ai_summary_json)
                )
                conn.commit()
                processed_count += 1
            except mysql.connector.Error as err:
                print(f"DB Error on upload: {err}")
            finally:
                cursor.close()
                conn.close()

    return jsonify({
        'success': True, 
        'message': f'Successfully processed {processed_count} of {len(files)} resumes.'
    })


# ... (add to the API ENDPOINTS section of your app.py) ...

@app.route('/api/candidate/<int:candidate_id>')
def get_candidate_details(candidate_id):
    """API endpoint to get full details for a single candidate."""
    conn = get_db_connection()
    if not conn: return jsonify({'error': 'Database failed'}), 500
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT c.*, j.title as job_title
        FROM candidates c
        LEFT JOIN jobs j ON c.applied_for_job_id = j.id
        WHERE c.id = %s
    """
    cursor.execute(query, (candidate_id,))
    candidate = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    if candidate:
        # The ai_summary is stored as a JSON string, so we parse it back into an object
        if isinstance(candidate.get('ai_summary'), str):
            try:
                candidate['ai_summary'] = json.loads(candidate['ai_summary'])
            except json.JSONDecodeError:
                candidate['ai_summary'] = {"error": "Could not parse AI summary."}
        return jsonify(candidate)
        
    return jsonify({'error': 'Candidate not found'}), 404

@app.route('/api/candidate/reject/<int:candidate_id>', methods=['POST'])
def reject_candidate(candidate_id):
    """API endpoint to change a candidate's stage to 'Rejected'."""
    conn = get_db_connection()
    if not conn: return jsonify({'success': False, 'message': 'Database failed'}), 500
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "UPDATE candidates SET stage = 'Rejected' WHERE id = %s",
            (candidate_id,)
        )
        conn.commit()
        return jsonify({'success': True, 'message': 'Candidate has been rejected.'})
    except mysql.connector.Error as err:
        return jsonify({'success': False, 'message': str(err)}), 500
    finally:
        cursor.close()
        conn.close()




@app.route('/analytics.html')
def analytics():
    return render_template('analytics.html', active_page='analytics')

@app.route('/settings.html')
def settings():
    return render_template('settings.html', active_page='settings')

@app.route('/help.html')
def help_support():
    return render_template('help.html', active_page='help')


# ====================================================================
# --- 4. API ENDPOINTS FOR DYNAMIC DATA ---
# ====================================================================

@app.route('/api/dashboard-data')
def dashboard_data():
    """Provides all data needed for the main dashboard."""
    conn = get_db_connection()
    if not conn: return jsonify({"error": "Database failed"}), 500
    cursor = conn.cursor(dictionary=True)

    # Metrics
    cursor.execute("SELECT COUNT(*) as count FROM jobs WHERE status = 'Active'")
    active_postings = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM candidates WHERE stage = 'New Application'")
    awaiting_review = cursor.fetchone()['count']

    cursor.execute("SELECT COUNT(*) as count FROM candidates WHERE stage = 'Interview'")
    interviews_scheduled = cursor.fetchone()['count']
    
    # Kanban data for a specific job (e.g., Senior Backend Engineer)
    kanban_data = {}
    stages = ['New Application', 'AI Reviewed', 'Shortlisted', 'Interview Stage']
    for stage in stages:
        cursor.execute("""
            SELECT c.id, c.name, c.ai_score, c.ai_summary
            FROM candidates c
            JOIN jobs j ON c.applied_for_job_id = j.id
            WHERE j.title = 'Senior Backend Engineer' AND c.stage = %s
        """, (stage.replace(" Stage", ""),)) # Match DB enum
        kanban_data[stage] = cursor.fetchall()

    cursor.close()
    conn.close()
    
    return jsonify({
        "metrics": {
            "active_postings": active_postings,
            "awaiting_review": awaiting_review,
            "interviews_scheduled": interviews_scheduled
        },
        "kanban": kanban_data
    })


@app.route('/api/analytics-data')
def analytics_data():
    """Provides all data for the analytics charts."""
    conn = get_db_connection()
    if not conn: return jsonify({"error": "Database failed"}), 500
    cursor = conn.cursor(dictionary=True)

    # Hiring Funnel
    funnel_query = """
    SELECT stage, COUNT(id) as count FROM candidates GROUP BY stage
    """
    cursor.execute(funnel_query)
    funnel_data = {row['stage']: row['count'] for row in cursor.fetchall()}

    # For simplicity, other charts will return static data for now
    # In a real app, you would query your DB for this info
    response_data = {
        "hiring_funnel": {
            "labels": ["New Application", "AI Reviewed", "Shortlisted", "Interview", "Offer", "Hired"],
            "values": [
                funnel_data.get("New Application", 0),
                funnel_data.get("AI Reviewed", 0),
                funnel_data.get("Shortlisted", 0),
                funnel_data.get("Interview", 0),
                funnel_data.get("Offer", 0),
                funnel_data.get("Hired", 0),
            ]
        },
        "application_sources": {
            "labels": ["LinkedIn", "Indeed", "Referral", "Website", "Other"],
            "values": [120, 90, 60, 30, 20] # Static for demo
        },
        "time_to_hire": {
            "labels": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
            "values": [30, 28, 32, 29, 31, 27] # Static for demo
        },
        "acceptance_rate": {
            "labels": ["Accepted", "Declined"],
            "values": [85, 15] # Static for demo
        }
    }

    cursor.close()
    conn.close()
    return jsonify(response_data)

@app.route('/api/submit-ticket', methods=['POST'])
def submit_ticket():
    """Handles submission from the help & support form."""
    data = request.get_json()
    name = data.get('name')
    email = data.get('email')
    message = data.get('message')

    if not all([name, email, message]):
        return jsonify({"success": False, "message": "Missing form data."}), 400

    conn = get_db_connection()
    if not conn: return jsonify({"success": False, "message": "Database error."}), 500
    cursor = conn.cursor()
    
    try:
        # Save to database
        cursor.execute(
            "INSERT INTO support_tickets (name, email, message) VALUES (%s, %s, %s)",
            (name, email, message)
        )
        conn.commit()
        
        # Send confirmation email
        email_sent, email_status = send_support_email(name, email, message)
        
        return jsonify({"success": True, "message": "Ticket submitted successfully!", "email_status": email_status})
    except mysql.connector.Error as err:
        return jsonify({"success": False, "message": f"Database error: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

# ====================================================================
# --- 5. RUN THE APPLICATION ---
# ====================================================================
if __name__ == '__main__':
    # When you first run, the DB and tables will be created if they don't exist.
    # You might need to run a separate script for initial setup in production.
    app.run(debug=True, port=5001)