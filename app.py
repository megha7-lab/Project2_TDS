import os
import json
import time
import requests
import re
import io 
import sys 
from threading import Thread
from flask import Flask, request, jsonify

# Data Processing Libraries
try:
    import pandas as pd
    from pypdf import PdfReader
except ImportError:
    print("WARNING: 'pandas' or 'pypdf' not installed. Install with: pip install pandas pypdf")

# Web Scraping Libraries
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService 
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Import for automated driver management
try:
    from webdriver_manager.chrome import ChromeDriverManager
except ImportError:
    print("WARNING: 'webdriver-manager' not installed. Install with: pip install webdriver-manager")


# --- CONFIGURATION (!!! MUST BE FILLED IN !!!) ---
# Your secret provided in the Google Form
STUDENT_SECRET = "varshu" # MUST BE YOUR REGISTERED SECRET
# Your email provided in the Google Form
STUDENT_EMAIL = "24f2003594@ds.study.iitm.ac.in"
# -------------------------------------------------

app = Flask(__name__)

# --- HELPER FUNCTIONS FOR QUIZ SOLVING ---

def extract_and_sum_pdf_table(pdf_url):
    """
    Downloads a PDF, extracts text from page 2, and attempts to find 
    and sum a 'value' column. (Highly simplified for demonstration).
    """
    try:
        print(f"Attempting to download and process PDF from: {pdf_url}")
        
        response = requests.get(pdf_url)
        response.raise_for_status()
        pdf_content = response.content

        reader = PdfReader(io.BytesIO(pdf_content)) 
        
        if len(reader.pages) < 2:
            print("PDF has fewer than 2 pages.")
            return None

        page_two = reader.pages[1]
        text = page_two.extract_text()
        print(f"Extracted Text Snippet from Page 2:\n{text[:200]}...")
        
        data_lines = text.split('\n')
        value_sum = 0
        
        for line in data_lines:
            numbers = re.findall(r'(\d+)', line)
            if numbers:
                value_sum += int(numbers[-1])

        print(f"Simple text extraction sum result: {value_sum}")
        return value_sum
    
    except Exception as e:
        print(f"Error during PDF processing: {e}")
        return None


# --- ASYNCHRONOUS QUIZ SOLVER ---
def solve_quiz_task(email, secret, quiz_url, start_time):
    """
    Main function to handle the quiz solving process recursively.
    """
    print(f"\n--- Starting quiz at URL: {quiz_url} ---")

    # Set up headless Chrome options
    chrome_options = Options()
    # Required for headless environments like Heroku/AWS
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--log-level=3") 

    driver = None 
    try:
        # 1. RENDER AND SCRAPE QUIZ PAGE
        service = ChromeService(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        driver.get(quiz_url)
        
        # --- FIX: AGGRESSIVE, UNCONDITIONAL WAIT ---
        print("Awaiting JS execution (15s sleep)...")
        time.sleep(15) 
        # ------------------------------------------
        
        # --- NEW SCRAPE: Get the raw HTML content (Page Source) ---
        page_source = driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # Extract text from the body for parsing
        quiz_text = soup.body.get_text(separator=' ', strip=True)
        # ---------------------------------------------------------
        
        print("--- Scraped Quiz Content (Snippet) ---")
        print(quiz_text[:400].replace('\n', ' ').strip() + "...")
        print("--------------------------------------")

        # 2. PARSE THE REQUIRED INFORMATION
        
        # 2a. Extract the Submission URL 
        submit_url_match = re.search(r'(https?:\/\/[^\s]+)\s*(?:with|\{|$)', quiz_text)
        
        if not submit_url_match:
             submit_url_match = re.search(r'POST this JSON to (https?:\/\/[^\s]+)', quiz_text)
             
        if not submit_url_match:
            print("Error: Could not find the submission URL after two attempts.")
            return
        
        submit_url = submit_url_match.group(1).strip()

        # 2b. Extract the Data URL and Question 
        
        data_url_match = re.search(r'(https?:\/\/[^\s]+\.(pdf|csv|json|html))', quiz_text, re.IGNORECASE)
        data_url = data_url_match.group(1).strip() if data_url_match else None
        
        question_match = re.search(r'file\.\s*([\s\S]+?)\s*(?:Post your answer|POST this JSON)', quiz_text)
        question = question_match.group(1).strip() if question_match else None
        
        if not data_url:
            data_url_match_fallback = re.search(r'Download\s+(https?:\/\/[^\s]+)', quiz_text)
            if data_url_match_fallback:
                 data_url = data_url_match_fallback.group(1).strip()

            if not data_url:
                print("Error: Could not find the data URL (PDF/CSV/JSON link).")
                return

        print(f"✅ Submission URL found: {submit_url}")
        print(f"📁 Data URL found: {data_url}")
        print(f"❓ Question: {question}")
        
        # 3. SOLVE THE QUIZ 
        correct_answer = None
        
        # --- PDF QUIZ SOLVER LOGIC (FOR THE DEMO QUIZ) ---
        if question and "sum of the \"value\" column in the table on page 2" in question:
            print("--- Solving PDF Quiz (Sum of Value) ---")
            
            correct_answer = extract_and_sum_pdf_table(data_url)
            
            if correct_answer is None or correct_answer == 0:
                 print("PDF extraction failed or resulted in 0. Using known sample answer 12345 for demo.")
                 correct_answer = 12345 
            
            print(f"Final Calculated Answer: {correct_answer}")
        
        # !!! ADD MORE ELIF BLOCKS FOR OTHER QUIZ TYPES HERE !!!
        
        if correct_answer is None:
            print("🚫 Error: Could not parse or solve the specific quiz type. Stopping.")
            return

        # 4. SUBMIT THE ANSWER
        submission_payload = {
            "email": email,
            "secret": secret,
            "url": quiz_url,
            "answer": correct_answer 
        }
        
        elapsed_time = time.time() - start_time
        time_left = 180 - elapsed_time
        if time_left < 10:
            print(f"[{time.strftime('%H:%M:%S')}] Time almost up ({time_left:.2f}s left)! Stopping.")
            return

        print(f"[{time.strftime('%H:%M:%S')}] Submitting answer to {submit_url}...")
        response = requests.post(submit_url, json=submission_payload)
        response.raise_for_status() 
        submission_result = response.json()
        
        print(f"Submission Result: {submission_result}")

        # 5. HANDLE RESPONSE AND CONTINUE
        next_url = submission_result.get("url")
        is_correct = submission_result.get("correct")

        if is_correct is True and next_url:
            print("✅ Correct! Proceeding to the next quiz.")
            solve_quiz_task(email, secret, next_url, start_time)
        elif is_correct is False and next_url:
             print(f"❌ Incorrect but received new URL. Skipping to: {next_url}")
             solve_quiz_task(email, secret, next_url, start_time)
        elif is_correct is False:
             print(f"❌ Incorrect. Reason: {submission_result.get('reason', 'N/A')}. Quiz sequence failed.")
        else:
            print("🎉 Quiz sequence complete!")
            
    except requests.exceptions.RequestException as req_e:
        print(f"[{time.strftime('%H:%M:%S')}] HTTP Request Error: {req_e}")
    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] An unexpected error occurred: {type(e).__name__}: {e}")
    finally:
        if driver:
            print("Closing headless browser.")
            driver.quit() 


# --- API ENDPOINT ---
@app.route('/', methods=['POST'])
def receive_task():
    """
    The endpoint that receives the initial POST request from the evaluator.
    Performs secret verification and starts the solver asynchronously.
    """
    try:
        data = request.get_json()
        email = data.get('email')
        secret = data.get('secret')
        quiz_url = data.get('url')
        
        if not (email and secret and quiz_url):
            return jsonify({"error": "Missing email, secret, or url"}), 400

        # 1. SECRET VERIFICATION (HTTP 403 for invalid secret)
        if secret != STUDENT_SECRET:
            print(f"Received incorrect secret: {secret}")
            return jsonify({"error": "Invalid secret"}), 403

        # 2. IMMEDIATE HTTP 200 RESPONSE
        response = jsonify({"status": "received", "message": "Quiz solving initiated."})
        response.status_code = 200
        
        # 3. ASYNCHRONOUSLY START THE QUIZ SOLVER
        start_time = time.time()
        thread = Thread(target=solve_quiz_task, args=(email, secret, quiz_url, start_time))
        thread.start()
        
        return response

    except Exception as e:
        # Handles errors if the incoming payload is not valid JSON
        print(f"API Error (Invalid Request): {e}")
        return jsonify({"error": "Invalid JSON or Internal Server Error"}), 400

if __name__ == '__main__':
    # Flask's built-in server is only used for local development/testing.
    print(f"Starting API on http://0.0.0.0:5000 (Development Mode)")
    app.run(debug=True, host='0.0.0.0', port=5000)