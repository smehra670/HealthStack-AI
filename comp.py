
import os, json, re
import requests
from flask import Flask, request, render_template_string, url_for, redirect, session


from health import (
    detect_food_description,
    estimate_calories_from_desc,
    start_symptom_analysis as start_symptom_session,  
    answer_question,
    get_session_state,
    reset_symptom_session,
)

import folium 

app = Flask(__name__, static_folder="agents", static_url_path="/static")
app.secret_key = os.environ.get('SECRET_KEY', 'health-app-secret-key-change-in-production')
UPLOAD_PATH = "tmp_upload.jpg"


NAVBAR_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');
  
  :root {
    --bg: #0a0b0f;
    --surface: #0f1117;
    --surface-elevated: #151821;
    --surface-glass: rgba(20, 24, 35, 0.4);
    --primary: #00d4ff;
    --primary-dark: #0099cc;
    --secondary: #8b5cf6;
    --accent: #f59e0b;
    --success: #10b981;
    --warning: #f59e0b;
    --error: #ef4444;
    --text: #ffffff;
    --text-muted: #9ca3af;
    --text-dim: #6b7280;
    --border: rgba(255, 255, 255, 0.08);
    --border-bright: rgba(255, 255, 255, 0.15);
    --shadow-sm: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
    --shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
    --shadow-md: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
    --shadow-lg: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
    --shadow-xl: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
    --gradient-primary: linear-gradient(135deg, #00d4ff 0%, #8b5cf6 100%);
    --gradient-surface: linear-gradient(135deg, rgba(20, 24, 35, 0.8) 0%, rgba(15, 17, 23, 0.9) 100%);
    --gradient-hero: radial-gradient(ellipse at top, rgba(0, 212, 255, 0.1) 0%, transparent 50%),
                     radial-gradient(ellipse at bottom right, rgba(139, 92, 246, 0.1) 0%, transparent 50%);
  }

  * {
    box-sizing: border-box;
  }

  body {
    margin: 0;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.6;
    overflow-x: hidden;
  }

  /* Animated background */
  body::before {
    content: '';
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: var(--gradient-hero);
    z-index: -1;
    animation: gradientShift 20s ease-in-out infinite;
  }

  @keyframes gradientShift {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.8; }
  }

  /* Floating particles animation */
  .particles {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: -1;
  }

  .particle {
    position: absolute;
    width: 2px;
    height: 2px;
    background: var(--primary);
    border-radius: 50%;
    opacity: 0.1;
    animation: float 20s infinite linear;
  }

  @keyframes float {
    0% { transform: translateY(100vh) rotate(0deg); opacity: 0; }
    10% { opacity: 0.1; }
    90% { opacity: 0.1; }
    100% { transform: translateY(-100vh) rotate(360deg); opacity: 0; }
  }

  /* Glassmorphism Navigation */
  .nav-wrap {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    z-index: 1000;
    backdrop-filter: blur(20px);
    background: rgba(10, 11, 15, 0.8);
    border-bottom: 1px solid var(--border);
    transition: all 0.3s ease;
  }

  .nav-wrap::before {
    content: '';
    position: absolute;
    inset: 0;
    background: var(--gradient-surface);
    opacity: 0.5;
    z-index: -1;
  }

  .nav {
    max-width: 1200px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    padding: 16px 24px;
    gap: 20px;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 12px;
    font-weight: 800;
    font-size: 20px;
    letter-spacing: -0.02em;
    color: var(--text);
  }

  .brand-icon {
    width: 32px;
    height: 32px;
    background: var(--gradient-primary);
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    box-shadow: 0 0 20px rgba(0, 212, 255, 0.3);
    animation: pulse 2s ease-in-out infinite;
  }

  @keyframes pulse {
    0%, 100% { box-shadow: 0 0 20px rgba(0, 212, 255, 0.3); }
    50% { box-shadow: 0 0 30px rgba(0, 212, 255, 0.5); }
  }

  .spacer { flex: 1; }

  .nav a {
    color: var(--text-muted);
    text-decoration: none;
    font-weight: 500;
    padding: 12px 20px;
    border-radius: 12px;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    border: 1px solid transparent;
    position: relative;
    overflow: hidden;
  }

  .nav a::before {
    content: '';
    position: absolute;
    inset: 0;
    background: var(--gradient-primary);
    opacity: 0;
    transition: opacity 0.3s ease;
    z-index: -1;
  }

  .nav a:hover {
    color: var(--text);
    border-color: var(--border-bright);
    transform: translateY(-2px);
  }

  .nav a:hover::before {
    opacity: 0.1;
  }

  .nav a.active {
    color: var(--text);
    background: rgba(0, 212, 255, 0.1);
    border-color: var(--primary);
    box-shadow: 0 0 20px rgba(0, 212, 255, 0.2);
  }

  /* Hero Section */
  .hero {
    background: var(--gradient-hero);
    padding: 120px 0 80px;
    position: relative;
    overflow: hidden;
  }

  .hero::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: 
      radial-gradient(circle at 20% 30%, rgba(0, 212, 255, 0.15) 0%, transparent 50%),
      radial-gradient(circle at 80% 70%, rgba(139, 92, 246, 0.15) 0%, transparent 50%),
      radial-gradient(circle at 50% 50%, rgba(245, 158, 11, 0.05) 0%, transparent 50%);
    animation: heroAnimation 15s ease-in-out infinite;
  }

  @keyframes heroAnimation {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.7; }
  }

  .wrap {
    max-width: 1200px;
    margin: 0 auto;
    padding: 0 24px;
  }

  .hero-content {
    text-align: center;
    position: relative;
    z-index: 1;
  }

  .hero-badge {
    display: inline-block;
    padding: 8px 16px;
    background: rgba(0, 212, 255, 0.1);
    border: 1px solid rgba(0, 212, 255, 0.2);
    border-radius: 24px;
    color: var(--primary);
    font-size: 14px;
    font-weight: 600;
    margin-bottom: 24px;
    backdrop-filter: blur(10px);
    animation: fadeInUp 1s ease-out;
  }

  .hero-title {
    font-size: clamp(2.5rem, 5vw, 4rem);
    font-weight: 900;
    line-height: 1.1;
    margin-bottom: 24px;
    background: linear-gradient(135deg, var(--text) 0%, var(--primary) 50%, var(--secondary) 100%);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: fadeInUp 1s ease-out 0.2s both;
  }

  .hero-subtitle {
    font-size: 1.25rem;
    color: var(--text-muted);
    max-width: 600px;
    margin: 0 auto 40px;
    font-weight: 400;
    animation: fadeInUp 1s ease-out 0.4s both;
  }

  .hero-buttons {
    display: flex;
    gap: 16px;
    justify-content: center;
    flex-wrap: wrap;
    margin-bottom: 40px;
    animation: fadeInUp 1s ease-out 0.6s both;
  }

  .hero-features {
    display: flex;
    gap: 24px;
    justify-content: center;
    flex-wrap: wrap;
    animation: fadeInUp 1s ease-out 0.8s both;
  }

  .feature-badge {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 16px;
    background: var(--surface-glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    color: var(--text-muted);
    font-size: 14px;
    backdrop-filter: blur(10px);
    transition: all 0.3s ease;
  }

  .feature-badge:hover {
    border-color: var(--border-bright);
    transform: translateY(-2px);
  }

  @keyframes fadeInUp {
    from {
      opacity: 0;
      transform: translateY(30px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  /* Buttons */
  .btn {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 14px 28px;
    border-radius: 12px;
    font-weight: 600;
    text-decoration: none;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    border: 2px solid transparent;
    position: relative;
    overflow: hidden;
    font-size: 16px;
  }

  .btn::before {
    content: '';
    position: absolute;
    inset: 0;
    background: inherit;
    opacity: 0;
    transition: opacity 0.3s ease;
    z-index: -1;
  }

  .btn-primary {
    background: var(--gradient-primary);
    color: white;
    box-shadow: 0 10px 30px rgba(0, 212, 255, 0.3);
  }

  .btn-primary:hover {
    transform: translateY(-3px);
    box-shadow: 0 15px 40px rgba(0, 212, 255, 0.4);
  }

  .btn-secondary {
    background: var(--surface-elevated);
    color: var(--text);
    border-color: var(--border-bright);
    backdrop-filter: blur(10px);
  }

  .btn-secondary:hover {
    border-color: var(--primary);
    transform: translateY(-2px);
  }

  button {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 14px 28px;
    border: 2px solid transparent;
    border-radius: 12px;
    cursor: pointer;
    font-weight: 600;
    font-size: 16px;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    background: var(--gradient-primary);
    color: white;
    box-shadow: 0 10px 30px rgba(0, 212, 255, 0.3);
    font-family: inherit;
  }

  button:hover {
    transform: translateY(-3px);
    box-shadow: 0 15px 40px rgba(0, 212, 255, 0.4);
  }

  button.secondary {
    background: var(--surface-elevated);
    color: var(--text);
    border-color: var(--border-bright);
    box-shadow: none;
  }

  button.secondary:hover {
    border-color: var(--primary);
    box-shadow: 0 10px 30px rgba(0, 212, 255, 0.2);
  }

  /* Cards */
  .card {
    background: var(--surface-glass);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 40px;
    backdrop-filter: blur(20px);
    box-shadow: var(--shadow-xl);
    position: relative;
    overflow: hidden;
    animation: slideUp 0.8s ease-out;
  }

  .card::before {
    content: '';
    position: absolute;
    inset: 0;
    background: var(--gradient-surface);
    opacity: 0.3;
    z-index: -1;
  }

  @keyframes slideUp {
    from {
      opacity: 0;
      transform: translateY(40px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  /* Page Layout */
  .page-wrap {
    padding: 140px 0 80px;
    min-height: 100vh;
  }

  h1 {
    font-size: 2.5rem;
    font-weight: 800;
    margin: 0 0 16px;
    color: var(--text);
    line-height: 1.2;
  }

  .help {
    color: var(--text-muted);
    font-size: 1.1rem;
    margin: 0 0 32px;
    line-height: 1.6;
  }

  /* Form Elements */
  input[type="file"],
  input[type="text"],
  textarea,
  select {
    width: 100%;
    padding: 16px 20px;
    border: 2px solid var(--border);
    background: var(--surface-elevated);
    color: var(--text);
    border-radius: 12px;
    font-size: 16px;
    font-family: inherit;
    transition: all 0.3s ease;
    backdrop-filter: blur(10px);
  }

  input[type="file"] {
    max-width: 400px;
  }

  input[type="text"] {
    max-width: 450px;
  }

  textarea {
    min-height: 120px;
    resize: vertical;
  }

  input:focus,
  textarea:focus,
  select:focus {
    outline: none;
    border-color: var(--primary);
    box-shadow: 0 0 0 4px rgba(0, 212, 255, 0.1);
  }

  .row {
    display: flex;
    gap: 20px;
    align-items: end;
    flex-wrap: wrap;
    margin-top: 24px;
  }

  /* Status Elements */
  .pill {
    display: inline-block;
    padding: 8px 16px;
    background: rgba(0, 212, 255, 0.15);
    color: var(--primary);
    border: 1px solid rgba(0, 212, 255, 0.2);
    border-radius: 24px;
    font-size: 14px;
    font-weight: 600;
    margin-bottom: 16px;
    backdrop-filter: blur(10px);
  }

  .total-calories {
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.2) 0%, rgba(16, 185, 129, 0.1) 100%);
    color: var(--success);
    padding: 24px;
    border-radius: 16px;
    margin-top: 24px;
    font-size: 1.5rem;
    font-weight: 800;
    text-align: center;
    border: 1px solid rgba(16, 185, 129, 0.2);
    backdrop-filter: blur(10px);
    box-shadow: 0 10px 30px rgba(16, 185, 129, 0.1);
  }

  /* Tables */
  table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 24px;
    background: var(--surface-elevated);
    border-radius: 16px;
    overflow: hidden;
    border: 1px solid var(--border);
    backdrop-filter: blur(10px);
  }

  th {
    background: rgba(255, 255, 255, 0.05);
    color: var(--text);
    font-weight: 700;
    text-align: left;
    padding: 16px 20px;
    border-bottom: 1px solid var(--border);
    font-size: 14px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }

  td {
    padding: 16px 20px;
    border-bottom: 1px solid var(--border);
    color: var(--text);
    transition: all 0.3s ease;
  }

  tr:hover {
    background: rgba(255, 255, 255, 0.03);
  }

  /* Progress Bar */
  .progress {
    background: var(--surface-elevated);
    height: 8px;
    border-radius: 10px;
    overflow: hidden;
    margin: 20px 0;
    border: 1px solid var(--border);
    position: relative;
  }

  .progress-bar {
    background: var(--gradient-primary);
    height: 100%;
    transition: width 0.6s cubic-bezier(0.4, 0, 0.2, 1);
    position: relative;
    overflow: hidden;
  }

  .progress-bar::after {
    content: '';
    position: absolute;
    inset: 0;
    background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.3), transparent);
    animation: shimmer 2s infinite;
  }

  @keyframes shimmer {
    0% { transform: translateX(-100%); }
    100% { transform: translateX(100%); }
  }

  /* Special Cards */
  .question-card {
    background: var(--surface-glass);
    border: 1px solid var(--border-bright);
    border-radius: 20px;
    padding: 32px;
    margin: 24px 0;
    backdrop-filter: blur(20px);
    box-shadow: var(--shadow-lg);
    position: relative;
  }

  .diagnosis-section {
    background: linear-gradient(135deg, rgba(245, 158, 11, 0.1) 0%, rgba(245, 158, 11, 0.05) 100%);
    border: 1px solid rgba(245, 158, 11, 0.3);
    border-radius: 20px;
    padding: 32px;
    margin: 24px 0;
    backdrop-filter: blur(10px);
  }

  .recommendations {
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(16, 185, 129, 0.05) 100%);
    border: 1px solid rgba(16, 185, 129, 0.3);
    border-radius: 20px;
    padding: 32px;
    margin: 24px 0;
    backdrop-filter: blur(10px);
  }

  .warning {
    background: linear-gradient(135deg, rgba(239, 68, 68, 0.1) 0%, rgba(239, 68, 68, 0.05) 100%);
    border: 1px solid rgba(239, 68, 68, 0.3);
    border-radius: 20px;
    padding: 24px;
    margin: 24px 0;
    backdrop-filter: blur(10px);
  }

  .error {
    background: linear-gradient(135deg, rgba(239, 68, 68, 0.15) 0%, rgba(239, 68, 68, 0.1) 100%);
    color: #fecaca;
    padding: 24px;
    border-radius: 16px;
    border: 1px solid rgba(239, 68, 68, 0.3);
    white-space: pre-wrap;
    backdrop-filter: blur(10px);
    font-family: 'JetBrains Mono', monospace;
  }

  .disclaimer {
    background: var(--surface-glass);
    padding: 20px;
    border-radius: 16px;
    font-size: 14px;
    color: var(--text-muted);
    margin-top: 24px;
    border: 1px solid var(--border);
    backdrop-filter: blur(10px);
  }

  .method-info {
    background: var(--surface-glass);
    padding: 20px;
    border-radius: 16px;
    margin-top: 16px;
    font-size: 14px;
    color: var(--text-muted);
    border: 1px solid var(--border);
    backdrop-filter: blur(10px);
  }

  /* Utility Classes */
  .muted {
    color: var(--text-muted);
    font-size: 14px;
  }

  .sources a {
    display: inline-block;
    margin-right: 16px;
    color: var(--primary);
    text-decoration: none;
    font-size: 13px;
    padding: 4px 12px;
    background: rgba(0, 212, 255, 0.1);
    border-radius: 12px;
    border: 1px solid rgba(0, 212, 255, 0.2);
    transition: all 0.3s ease;
  }

  .sources a:hover {
    background: rgba(0, 212, 255, 0.2);
    transform: translateY(-1px);
  }

  /* Lists */
  ul {
    padding-left: 20px;
  }

  li {
    margin-bottom: 12px;
    line-height: 1.6;
  }

  /* Map styling */
  #mapbox {
    border-radius: 20px !important;
    overflow: hidden !important;
    border: 1px solid var(--border) !important;
    box-shadow: var(--shadow-xl) !important;
  }

  /* Responsive Design */
  @media (max-width: 768px) {
    .nav {
      padding: 12px 16px;
      gap: 12px;
    }
    
    .brand {
      font-size: 18px;
    }

    .hero {
      padding: 100px 0 60px;
    }

    .wrap {
      padding: 0 16px;
    }

    .card {
      padding: 24px;
    }

    .page-wrap {
      padding: 120px 0 60px;
    }

    .hero-buttons {
      flex-direction: column;
      align-items: center;
    }

    .hero-features {
      flex-direction: column;
      align-items: center;
    }

    .row {
      flex-direction: column;
      align-items: stretch;
    }

    h1 {
      font-size: 2rem;
    }
  }

  /* Scrollbar styling */
  ::-webkit-scrollbar {
    width: 8px;
  }

  ::-webkit-scrollbar-track {
    background: var(--surface);
  }

  ::-webkit-scrollbar-thumb {
    background: var(--primary);
    border-radius: 4px;
  }

  ::-webkit-scrollbar-thumb:hover {
    background: var(--primary-dark);
  }
</style>

<!-- Particle System -->
<div class="particles">
  <div class="particle" style="left: 10%; animation-delay: 0s;"></div>
  <div class="particle" style="left: 20%; animation-delay: 2s;"></div>
  <div class="particle" style="left: 30%; animation-delay: 4s;"></div>
  <div class="particle" style="left: 40%; animation-delay: 6s;"></div>
  <div class="particle" style="left: 50%; animation-delay: 8s;"></div>
  <div class="particle" style="left: 60%; animation-delay: 10s;"></div>
  <div class="particle" style="left: 70%; animation-delay: 12s;"></div>
  <div class="particle" style="left: 80%; animation-delay: 14s;"></div>
  <div class="particle" style="left: 90%; animation-delay: 16s;"></div>
</div>
"""

def _navbar(active: str) -> str:
    return (
        NAVBAR_CSS +
        '<div class="nav-wrap">'
        '  <div class="nav">'
        '    <div class="brand">'
        '      <div class="brand-icon">🏥</div>'
        '      <span>HealthStack AI</span>'
        '    </div>'
        f'   <a href="{url_for("index")}" class="{"active" if active=="cal" else ""}">🍽️ Calorie AI</a>'
        f'   <a href="{url_for("symptom_page")}" class="{"active" if active=="symptom" else ""}">🩺 Symptom AI</a>'
        f'   <a href="{url_for("map_page")}" class="{"active" if active=="map" else ""}">🗺️ Care Finder</a>'
        '    <div class="spacer"></div>'
        '    <a href="#about">About</a>'
        '  </div>'
        '</div>'
    )

def _hero_section() -> str:
    return (
        '<div class="hero">'
        '  <div class="wrap">'
        '    <div class="hero-content">'
        '      <div class="hero-badge">🏆 AI-Powered Health & Wellness Platform</div>'
        '      <h1 class="hero-title">Your Personal Health Assistant</h1>'
        '      <p class="hero-subtitle">Advanced AI technology for calorie tracking, symptom analysis, and healthcare navigation — all in one seamless platform</p>'
        '      <div class="hero-buttons">'
        f'        <a class="btn btn-primary" href="{url_for("index")}">🚀 Try Calorie AI</a>'
        f'        <a class="btn btn-secondary" href="{url_for("symptom_page")}">🔍 Symptom Checker</a>'
        '      </div>'
        '      <div class="hero-features">'
        '        <div class="feature-badge"><span>✨</span> AI-Powered Analysis</div>'
        '        <div class="feature-badge"><span>🔒</span> Privacy First</div>'
        '        <div class="feature-badge"><span>⚡</span> Instant Results</div>'
        '        <div class="feature-badge"><span>🎯</span> Medical Grade</div>'
        '      </div>'
        '    </div>'
        '  </div>'
        '</div>'
    )


CALORIES_PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI Calorie Estimator - HealthStack</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🍽️</text></svg>">
</head>
<body>
  {{ navbar|safe }}
  {{ hero|safe if hero else '' }}
  <div class="wrap {% if hero %}page-wrap with-hero{% else %}page-wrap{% endif %}">
    <div class="card">
      <h1>🍽️ AI Calorie Estimator</h1>
      <p class="help">Upload any food photo and get an instant, detailed calorie breakdown powered by advanced AI. Our system identifies ingredients, estimates portions, and provides accurate nutritional data with scientific sources.</p>

      <form action="{{ url_for('analyze') }}" method="post" enctype="multipart/form-data">
        <div class="row">
          <input type="file" name="image" accept="image/*" required />
          <button type="submit">🔍 Analyze Food</button>
        </div>
      </form>

      {% if food_desc %}
      <div style="margin-top:32px">
        <span class="pill">🎯 AI Detection Results</span>
        <div style="margin-top:12px; font-size:18px; font-weight:500; line-height:1.5;">{{ food_desc }}</div>
      </div>
      {% endif %}

      {% if parsed %}
      <div style="margin-top:32px">
        <span class="pill">📊 Nutritional Breakdown</span>
        <table>
          <thead>
            <tr>
              <th>Food Item</th>
              <th>Serving Size</th>
              <th>Mass (g)</th>
              <th>kcal/100g</th>
              <th>Total kcal</th>
              <th>Sources</th>
            </tr>
          </thead>
          <tbody>
            {% for item in parsed["items"] %}
            <tr>
              <td><strong>{{ item.get("name", "Unknown") }}</strong></td>
              <td>{{ item.get("serving", "1 serving") }}</td>
              <td class="muted">{{ "%.0f"|format(item.get("assumed_mass_g", 0)) if item.get("assumed_mass_g") else "—" }}</td>
              <td class="muted">{{ "%.0f"|format(item.get("kcal_per_100g", 0)) if item.get("kcal_per_100g") else "—" }}</td>
              <td><strong style="color:var(--success);">{{ "%.0f"|format(item.get("estimated_kcal", 0)) }}</strong></td>
              <td class="sources">
                {% for source in item.get("sources", []) %}
                  <a href="{{ source }}" target="_blank" rel="noopener">Source {{ loop.index }}</a>
                {% endfor %}
                {% if not item.get("sources") %}
                  <span class="muted">—</span>
                {% endif %}
              </td>
            </tr>
            {% endfor %}
          </tbody>
        </table>

        <div class="total-calories">
          🔥 Total Meal Calories: {{ "%.0f"|format(parsed["total_kcal"]) }} kcal
        </div>

        {% if parsed.get("method") %}
        <div class="method-info">
          <strong>🧠 AI Analysis Method:</strong> {{ parsed.get("method", "") }}
        </div>
        {% endif %}
      </div>
      {% endif %}

      {% if error %}
      <div class="error" style="margin-top:24px">
        <strong>⚠️ Analysis Error:</strong><br>{{ error }}
      </div>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""


SYMPTOM_PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI Symptom Checker - HealthStack</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🩺</text></svg>">
</head>
<body>
  {{ navbar|safe }}
  <div class="wrap page-wrap">
    <div class="card">
      <h1>🩺 AI Symptom Checker</h1>
      <p class="help">Describe your symptoms and receive intelligent health guidance through our advanced AI system. Get personalized questions, potential condition analysis, and evidence-based recommendations.</p>

      {% if not session_active and not diagnosis_complete %}
        <!-- Initial symptom input -->
        <form action="{{ url_for('start_symptom_route') }}" method="post">
          <div style="margin-top: 32px;">
            <label for="symptom" style="display: block; margin-bottom: 12px; font-weight: 700; font-size: 18px; color: var(--text);">What symptoms are you experiencing?</label>
            <textarea name="symptom" id="symptom" placeholder="Describe your symptoms in detail (e.g., 'persistent headache with sensitivity to light', 'sharp stomach pain after eating', 'difficulty breathing during exercise')" required style="font-size: 16px;"></textarea>
          </div>
          <div class="row">
            <button type="submit">🚀 Start AI Analysis</button>
          </div>
        </form>

      {% elif session_active and not diagnosis_complete %}
        <!-- Question answering phase -->
        <div class="question-card">
          <span class="pill">🤖 AI Question {{ current_question }} of {{ total_questions }}</span>
          <div class="progress">
            <div class="progress-bar" style="width: {{ (current_question / total_questions * 100)|round }}%;"></div>
          </div>

          {% if initial_symptom %}
            <div style="background: rgba(0, 212, 255, 0.1); border: 1px solid rgba(0, 212, 255, 0.2); padding: 16px; border-radius: 12px; margin: 20px 0; backdrop-filter: blur(10px);">
              <strong style="color: var(--primary);">📋 Your Initial Symptom:</strong> {{ initial_symptom }}
            </div>
          {% endif %}

          <form action="{{ url_for('answer_symptom_question') }}" method="post">
            <div style="margin: 24px 0;">
              <label style="display: block; margin-bottom: 16px; font-weight: 700; font-size: 18px; color: var(--text);">
                {{ current_question_text }}
              </label>
              <textarea name="answer" placeholder="Please provide as much detail as possible to help our AI give you the most accurate analysis..." required style="min-height: 140px; font-size: 16px;"></textarea>
            </div>
            <div class="row">
              <button type="submit">✨ Submit Answer</button>
              <button type="submit" name="reset" value="1" class="secondary">🔄 Start Over</button>
            </div>
          </form>
        </div>

      {% elif diagnosis_complete and diagnosis_data %}
        <!-- Final diagnosis results -->
        <div class="diagnosis-section">
          <span class="pill" style="background: rgba(245, 158, 11, 0.15); color: var(--warning); border-color: rgba(245, 158, 11, 0.3);">🔍 AI Analysis Complete</span>
          <h2 style="margin: 20px 0 16px; color: var(--warning); font-size: 1.8rem;">{{ diagnosis_data.get('diagnosis', 'Analysis Complete') }}</h2>
          <p style="line-height: 1.7; margin-bottom: 20px; font-size: 16px;">{{ diagnosis_data.get('explanation', 'Based on your symptoms, here is our analysis.') }}</p>
        </div>

        {% if diagnosis_data.get('recommendations') %}
        <div class="recommendations">
          <span class="pill" style="background: rgba(16,185,129,0.15); color: var(--success); border-color: rgba(16,185,129,0.3);">💡 Self-Care Recommendations</span>
          <ul style="margin-top: 16px;">
            {% for rec in diagnosis_data['recommendations'] %}
              <li style="font-size: 16px;">{{ rec }}</li>
            {% endfor %}
          </ul>
        </div>
        {% endif %}

        {% if diagnosis_data.get('seek_help_if') %}
        <div class="warning">
          <span class="pill" style="background: rgba(239,68,68,0.15); color: var(--error); border-color: rgba(239,68,68,0.3);">⚠️ Seek Medical Help If:</span>
          <p style="margin: 16px 0 0; line-height: 1.7; font-size: 16px;">{{ diagnosis_data['seek_help_if'] }}</p>
        </div>
        {% endif %}

        {% if diagnosis_data.get('medical_resources') %}
        <div style="margin: 32px 0;">
          <span class="pill" style="background: rgba(139,92,246,0.15); color: var(--secondary); border-color: rgba(139,92,246,0.3);">📚 Medical Resources</span>
          <div style="margin-top: 16px; display: flex; gap: 12px; flex-wrap: wrap;">
            {% for resource in diagnosis_data['medical_resources'] %}
              <a href="{{ resource.get('url', '#') }}" target="_blank" rel="noopener" 
                 style="display: inline-block; padding: 12px 20px; background: rgba(139,92,246,0.1); color: var(--secondary); text-decoration: none; border-radius: 12px; font-size: 14px; border: 1px solid rgba(139,92,246,0.2); font-weight: 600; transition: all 0.3s ease;">
                {{ resource.get('title', 'Medical Resource') }} →
              </a>
            {% endfor %}
          </div>
        </div>
        {% endif %}

        <div class="disclaimer">
          <strong>⚠️ Important Medical Disclaimer:</strong><br>
          {{ diagnosis_data.get('disclaimer', 'This AI analysis is for informational purposes only and should not replace professional medical advice. Please consult with a qualified healthcare provider for proper diagnosis and treatment. If you are experiencing a medical emergency, call emergency services immediately.') }}
        </div>

        <div class="row" style="margin-top: 32px;">
          <form action="{{ url_for('reset_symptom_checker') }}" method="post">
            <button type="submit" class="secondary">🔄 Check New Symptoms</button>
          </form>
        </div>

      {% endif %}

      {% if error %}
      <div class="error" style="margin-top: 24px;">
        <strong>⚠️ System Error:</strong><br>{{ error }}
      </div>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""


MAP_PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Medical Care Finder - HealthStack</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🗺️</text></svg>">
</head>
<body>
  {{ navbar|safe }}
  <div class="wrap page-wrap">
    <div class="card">
      <h1>🗺️ Medical Care Finder</h1>
      <p class="help">Instantly locate nearby medical facilities using advanced mapping technology. Enter your UK postcode to find pharmacies, clinics, hospitals, and blood banks in your area with real-time data.</p>

      <form method="GET" action="{{ url_for('map_page') }}" style="margin-bottom:32px;">
        <div class="row">
          <input type="text" name="postcode" placeholder="Enter UK postcode (e.g., SW1A 1AA, M1 1AA, B1 1BB)" value="{{ postcode or '' }}" required style="min-width:280px; font-size: 16px;">
          <select name="kind" style="max-width:200px; font-size: 16px;">
            <option value="pharmacy" {% if kind=='pharmacy' %}selected{% endif %}>💊 Pharmacy</option>
            <option value="clinic" {% if kind=='clinic' %}selected{% endif %}>🏥 Clinic</option>
            <option value="hospital" {% if kind=='hospital' %}selected{% endif %}>🚑 Hospital</option>
            <option value="blood_bank" {% if kind=='blood_bank' %}selected{% endif %}>🩸 Blood Bank</option>
          </select>
          <button type="submit">🔍 Find Locations</button>
        </div>
      </form>

      {% if error %}
      <div class="error" style="margin-bottom:24px;">
        <strong>🚫 Location Error:</strong><br>{{ error }}
      </div>
      {% endif %}

      <div id="mapbox" style="margin-top:24px; height:600px; border-radius:20px; overflow:hidden; border:1px solid var(--border); box-shadow: var(--shadow-xl);">
        {{ map_html|safe }}
      </div>

      {% if center %}
      <div style="margin-top:20px; text-align:center; padding: 16px; background: var(--surface-glass); border: 1px solid var(--border); border-radius: 12px; backdrop-filter: blur(10px);">
        <div style="color: var(--text-muted); font-size: 14px;">
          📍 <strong>Search Center:</strong> {{ "%.4f"|format(center.lat) }}, {{ "%.4f"|format(center.lon) }} 
          <span style="margin: 0 12px;">•</span> 
          <strong style="color: var(--primary);">{{ count }}</strong> {{ kind.replace('_', ' ').title() }}{{ 's' if count != 1 else '' }} found within 3km
        </div>
      </div>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""

def _strip_code_fences(s: str) -> str:
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", s.strip(), flags=re.IGNORECASE | re.DOTALL)


@app.route("/", methods=["GET"])
def index():
    return render_template_string(CALORIES_PAGE, 
                                navbar=_navbar("cal"), 
                                hero=_hero_section(),
                                food_desc=None, parsed=None, error=None)

@app.route("/analyze", methods=["POST"])
def analyze():
    food_desc, parsed, error = None, None, None
    try:
        img = request.files.get("image")
        if not img:
            error = "No image uploaded."
        else:
            img.save(UPLOAD_PATH)

       
            food_desc = detect_food_description(UPLOAD_PATH)

            if food_desc.lower() == "no identifiable food":
                error = "No identifiable food found in the image. Please upload a clear photo of food."
            else:
             
                calorie_data = estimate_calories_from_desc(food_desc)
                parsed = calorie_data

    except Exception as e:
        error = f"An error occurred while processing the image: {str(e)}"
    finally:
   
        try:
            os.remove(UPLOAD_PATH)
        except Exception:
            pass

    return render_template_string(CALORIES_PAGE, 
                                navbar=_navbar("cal"), 
                                hero=None,
                                food_desc=food_desc, parsed=parsed, error=error)


@app.route("/symptoms", methods=["GET"])
def symptom_page():
    """Main symptom checker page"""
    state = get_session_state()

    template_vars = {
        "navbar": _navbar("symptom"),
        "session_active": state.get("session_active", False),
        "diagnosis_complete": state.get("diagnosis_complete", False),
        "diagnosis_data": state.get("final_result"),
        "current_question": state.get("current_question", 0) + 1,
        "total_questions": len(state.get("questions_asked", [])),
        "initial_symptom": state.get("initial_symptom"),
        "error": None
    }


    if state.get("session_active") and not state.get("diagnosis_complete"):
        questions = state.get("questions_asked", [])
        current_idx = state.get("current_question", 0)
        if current_idx < len(questions):
            template_vars["current_question_text"] = questions[current_idx]

    return render_template_string(SYMPTOM_PAGE, **template_vars)

@app.route("/symptoms/start", methods=["POST"])
def start_symptom_route():  
    """Start new symptom analysis"""
    try:
        symptom = request.form.get("symptom", "").strip()
        if not symptom:
            return render_template_string(
                SYMPTOM_PAGE,
                navbar=_navbar("symptom"),
                session_active=False,
                diagnosis_complete=False,
                error="Please describe your symptom."
            )

     
     
        result = start_symptom_session(symptom)  
        if not result.get("success"):
            return render_template_string(
                SYMPTOM_PAGE,
                navbar=_navbar("symptom"),
                session_active=False,
                diagnosis_complete=False,
                error=result.get("error", "Failed to start analysis")
            )
    except Exception as e:
        return render_template_string(
            SYMPTOM_PAGE,
            navbar=_navbar("symptom"),
            session_active=False,
            diagnosis_complete=False,
            error=f"Error starting analysis: {str(e)}"
        )

    return redirect(url_for("symptom_page"))

@app.route("/symptoms/answer", methods=["POST"])
def answer_symptom_question():
    """Process answer to symptom question"""
    try:
      
        if request.form.get("reset"):
            reset_symptom_session()
            return redirect(url_for("symptom_page"))

        answer = request.form.get("answer", "").strip()
        if not answer:
            return redirect(url_for("symptom_page"))

        result = answer_question(answer)
        if not result.get("success"):
            return render_template_string(
                SYMPTOM_PAGE,
                navbar=_navbar("symptom"),
                session_active=True,
                diagnosis_complete=False,
                error=result.get("error", "Failed to process answer")
            )

    except Exception as e:
        return render_template_string(
            SYMPTOM_PAGE,
            navbar=_navbar("symptom"),
            session_active=True,
            diagnosis_complete=False,
            error=f"Error processing answer: {str(e)}"
        )

    return redirect(url_for("symptom_page"))

@app.route("/symptoms/reset", methods=["POST"])
def reset_symptom_checker():
    """Reset symptom checker session"""
    reset_symptom_session()
    return redirect(url_for("symptom_page"))


def geocode_postcode(postcode: str):
    """Convert UK postcode to lat/lon coordinates"""
    try:
        url = "https://nominatim.openstreetmap.org/search"
        params = {
            "format": "json",
            "q": f"{postcode}, UK",
            "addressdetails": 1,
            "limit": 1,
            "countrycodes": "gb"
        }
        headers = {"User-Agent": "health-app/1.0 (contact@example.com)"}
        r = requests.get(url, params=params, headers=headers, timeout=10)
        r.raise_for_status()
        data = r.json()
        if not data:
            return None
        return {"lat": float(data[0]["lat"]), "lon": float(data[0]["lon"])}
    except Exception as e:
        print(f"Geocoding error: {e}")
        return None

def overpass_nearby(kind: str, lat: float, lon: float, radius_m=3000):
    """Find nearby medical facilities using Overpass API"""
    try:
        amenity_map = {
            "pharmacy": 'amenity="pharmacy"',
            "clinic": 'amenity="clinic"',
            "hospital": 'amenity="hospital"',
            "blood_bank": 'healthcare="blood_bank"'
        }
        filter_tag = amenity_map.get(kind, 'amenity="pharmacy"')

        overpass_query = f"""
        [out:json][timeout:25];
        (
          nwr(around:{radius_m},{lat},{lon})[{filter_tag}];
        );
        out center 30;
        """

        response = requests.post(
            "https://overpass-api.de/api/interpreter",
            data=overpass_query,
            timeout=30
        )
        response.raise_for_status()
        data = response.json()

        results = []
        for element in data.get("elements", []):
            lat_coord = element.get("lat") or (element.get("center") or {}).get("lat")
            lon_coord = element.get("lon") or (element.get("center") or {}).get("lon")
            if lat_coord is None or lon_coord is None:
                continue
            tags = element.get("tags", {})
            name = tags.get("name", f"{kind.replace('_', ' ').title()}")
            results.append({ "name": name, "lat": float(lat_coord), "lon": float(lon_coord) })
        return results
    except Exception as e:
        print(f"Overpass API error: {e}")
        return []


@app.route("/map", methods=["GET"])
def map_page():
    postcode = request.args.get("postcode", "").strip().upper()
    kind = request.args.get("kind", "pharmacy")

    map_html, center, error, count = "", None, None, 0

    if postcode:
        try:
            center = geocode_postcode(postcode)
            if not center:
                error = f"Could not find location for postcode '{postcode}'. Please check the postcode and try again."
            else:
                pois = overpass_nearby(kind, center["lat"], center["lon"])
                count = len(pois)

                m = folium.Map(location=[center["lat"], center["lon"]], zoom_start=14, control_scale=True, tiles='OpenStreetMap')

                folium.Marker(
                    [center["lat"], center["lon"]],
                    tooltip=f"📍 {postcode}",
                    popup=f"<b>{postcode}</b><br>Search Center",
                    icon=folium.Icon(color="blue", icon="home", prefix="fa")
                ).add_to(m)

                for poi in pois:
                    folium.Marker(
                        [poi["lat"], poi["lon"]],
                        tooltip=poi["name"],
                        popup=f"<b>{poi['name']}</b><br>{kind.replace('_', ' ').title()}",
                        icon=folium.Icon(color="red", icon="plus", prefix="fa")
                    ).add_to(m)

                if count == 0 and kind != "blood_bank":
                    error = f"No {kind.replace('_', ' ')}s found within 3km. The map shows the searched location."
                map_html = m._repr_html_()
        except Exception as e:
            error = f"Error processing request: {str(e)}"

    if not postcode and not map_html:
        m = folium.Map(location=[51.5074, -0.1278], zoom_start=10, control_scale=True)
        folium.Marker(
            [51.5074, -0.1278],
            tooltip="London",
            popup="<b>London</b><br>Enter a postcode to search for medical facilities",
            icon=folium.Icon(color="blue", icon="info-sign")
        ).add_to(m)
        map_html = m._repr_html_()

    return render_template_string(
        MAP_PAGE,
        navbar=_navbar("map"),
        map_html=map_html,
        postcode=postcode,
        kind=kind,
        center=center,
        count=count,
        error=error
    )


@app.errorhandler(404)
def not_found_error(error):
    return render_template_string("""
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Page Not Found - HealthStack</title>
    </head>
    <body>
    {{ navbar|safe }}
    <div class="wrap page-wrap">
      <div class="card" style="text-align: center;">
        <div style="font-size: 4rem; margin-bottom: 24px;">🔍</div>
        <h1>Page Not Found</h1>
        <p class="help">The page you're looking for doesn't exist or has been moved.</p>
        <div style="margin-top: 32px;">
          <a href="{{ url_for('index') }}" class="btn btn-primary">🏠 Back to Home</a>
        </div>
      </div>
    </div>
    </body>
    </html>
    """, navbar=_navbar("")), 404

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)