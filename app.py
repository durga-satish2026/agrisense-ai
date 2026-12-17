import streamlit as st
import sqlite3
import pandas as pd
import numpy as np
import folium
from streamlit_folium import st_folium
from PIL import Image
import datetime
import random

# పేజీ సెటప్
st.set_page_config(page_title="AGRI SENSE AI", page_icon="🌱", layout="wide")

# Session State ఇనిషియలైజేషన్
if "last_result" not in st.session_state:
    st.session_state.last_result = None

# డేటాబేస్ సెటప్ (SQLite)
def init_db():
    conn = sqlite3.connect('agrisense.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS reports
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  farmer_name TEXT,
                  location TEXT,
                  lat REAL,
                  lon REAL,
                  crop_type TEXT,
                  disease TEXT,
                  risk_level TEXT,
                  recommendation TEXT,
                  timestamp TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM reports")
    if c.fetchone()[0] == 0:
        sample_data = [
            ("Ramesh", "Kakinada", 16.9891, 82.2475, "Paddy (వరి)", "Leaf Blight", "High", "Spray Copper Oxychloride & reduce excess water.", "2026-12-16 09:30"),
            ("Suresh", "Kakinada", 16.9950, 82.2510, "Paddy (వరి)", "Leaf Blight", "High", "Spray Copper Oxychloride & reduce excess water.", "2026-12-16 10:15"),
            ("Venkat", "Amalapuram", 16.5787, 82.0061, "Coconut (కొబ్బరి)", "Pest Attack", "Medium", "Use Neem oil spray and clean crown area.", "2026-12-16 11:00"),
            ("Lakshmi", "Rajahmundry", 17.0005, 81.8040, "Chilli (మిర్చి)", "Nutrient Deficiency", "Low", "Apply balanced NPK fertilizer.", "2026-12-16 12:20")
        ]
        c.executemany("INSERT INTO reports (farmer_name, location, lat, lon, crop_type, disease, risk_level, recommendation, timestamp) VALUES (?,?,?,?,?,?,?,?,?)", sample_data)
    conn.commit()
    conn.close()

init_db()

# లొకేషన్ కోఆర్డినేట్స్ (AP ప్రాంతాలు)
LOCATIONS = {
    "Kakinada": (16.9891, 82.2475),
    "Amalapuram": (16.5787, 82.0061),
    "Rajahmundry": (17.0005, 81.8040),
    "Peddapuram": (17.0766, 82.1376),
    "Ramachandrapuram": (16.8369, 82.0297)
}

# AI Image Vision & Symptom Analysis ఫంక్షన్
def analyze_crop_image(image, crop_type, symptoms):
    symptoms_lower = symptoms.strip().lower()
    
    # ఇమేజ్ నుండి RGB పిక్సెల్స్ విశ్లేషణ (Computer Vision Logic)
    img_rgb = image.convert("RGB").resize((150, 150))
    arr = np.array(img_rgb, dtype=float)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    
    # పచ్చని పిక్సెల్స్ (Healthy Green) vs పసుపు/గోధుమ పిక్సెల్స్ (Yellow/Brown Disease)
    healthy_green = np.sum((G > R + 12) & (G > B + 12))
    diseased_yellow_brown = np.sum((R > G - 5) & (R > 90) & (G > 60) & (B < 100))
    total_leaf_pixels = healthy_green + diseased_yellow_brown + 1
    
    disease_ratio = diseased_yellow_brown / total_leaf_pixels

    # 1. ముందుగా సింప్టమ్స్ రాస్తే వాటికి ప్రాధాన్యత
    if any(word in symptoms_lower for word in ["hole", "insect", "pest", "worm", "purugu", "leaf eat"]):
        disease = "Stem Borer / Pest Attack (పురుగు దాడి)"
        rec = "1. వేప నూనె (Neem Oil 5ml/liter) పిచికారీ చేయండి.\n2. పంట పొలంలో లింగాకర్షక బుట్టలు (Pheromone traps) ఏర్పాటు చేయండి."
        is_healthy = False
    elif any(word in symptoms_lower for word in ["spot", "yellow", "blight", "brown", "dry", "machalu"]):
        disease = "Leaf Blight (ఆకు ఎండు తెగులు)"
        rec = "1. నత్రజని (Urea) వాడకం తగ్గించండి.\n2. Copper Oxychloride (3g/liter) పిచికారీ చేయండి.\n3. పొలంలో నీరు నిల్వ ఉండకుండా చూడండి."
        is_healthy = False
    elif any(word in symptoms_lower for word in ["healthy", "good", "normal", "fine", "bagundhi"]):
        disease = "Healthy Crop (పంట ఆరోగ్యంగా ఉంది)"
        rec = "1. మీ పంట చాలా ఆరోగ్యంగా ఉంది, ఎటువంటి తెగులు లక్షణాలు లేవు.\n2. ప్రస్తుత నీటి యాజమాన్యం మరియు ఎరువుల మోతాదును ఇలాగే కొనసాగించండి."
        is_healthy = True
    # 2. సింప్టమ్స్ రాయకపోతే ఆటోమేటిక్‌గా ఫోటోలోని ఆకు రంగును బట్టి AI గుర్తిస్తుంది!
    else:
        if disease_ratio > 0.28:
            disease = "Leaf Blight / Fungal Infection (ఆకు ఎండు తెగులు)"
            rec = "1. ఆకుపై పసుపు/గోధుమ రంగు మచ్చలు గుర్తించబడ్డాయి.\n2. Copper Oxychloride (3g/liter) లేదా Mancozeb పిచికారీ చేయండి.\n3. పొలంలో అధిక నీరు నిల్వ ఉండకుండా చూడండి."
            is_healthy = False
        elif disease_ratio > 0.15:
            disease = "Early Nutrient Deficiency / Stress (ప్రారంభ పోషక లోపం)"
            rec = "1. ఆకులలో స్వల్ప రంగు మార్పు కనిపిస్తోంది.\n2. భూసార పరీక్ష ఆధారంగా సమతుల్య NPK ఎరువులు వేయండి.\n3. తగినంత తేమ ఉండేలా నీటి తడులు ఇవ్వండి."
            is_healthy = False
        else:
            disease = "Healthy Crop (పంట ఆరోగ్యంగా ఉంది)"
            rec = "1. ఆకు పూర్తిగా పచ్చగా, ఆరోగ్యంగా ఉన్నట్లు AI గుర్తించింది.\n2. ఎటువంటి పురుగుమందులు పిచికారీ చేయాల్సిన అవసరం లేదు.\n3. వారానికోసారి పొలాన్ని పరిశీలిస్తూ ఉండండి."
            is_healthy = True

    return disease, rec, is_healthy

# హెడర్
st.title("🌱 AGRI SENSE AI - Smart Farms. Smarter Decisions.")
st.markdown("**AI-Powered Predictive Crop Intelligence & Outbreak Prevention System**")
st.divider()

# మెనూ ట్యాబ్స్
tab1, tab2 = st.tabs(["👨‍🌾 Farmer Portal (రైతు పోర్టల్)", "🗺️ Outbreak Map & Officer Dashboard (డ్యాష్‌బోర్డ్)"])

# ================= TAB 1: FARMER PORTAL =================
with tab1:
    st.subheader("📸 Report a Crop Issue (పంట పరిస్థితిని తనిఖీ చేయండి)")
    
    col1, col2 = st.columns(2)
    with col1:
        farmer_name = st.text_input("Farmer Name (రైతు పేరు)", placeholder="ఉదా: సతీష్")
        location = st.selectbox("Select Location (ప్రాంతం)", list(LOCATIONS.keys()))
        crop_type = st.selectbox("Select Crop (పంట రకం)", ["Paddy (వరి)", "Chilli (మిర్చి)", "Cotton (పత్తి)", "Coconut (కొబ్బరి)", "Vegetables (కూరగాయలు)"])
        symptoms = st.text_area("Describe Symptoms (ఐచ్ఛికం - ఫోటో అప్‌లోడ్ చేస్తే AI ఆటోమేటిక్‌గా గుర్తిస్తుంది)", placeholder="ఉదా: ఆకులపై మచ్చలు ఉన్నాయి (లేదా ఖాళీగా వదిలేయండి)")

    with col2:
        uploaded_file = st.file_uploader("Upload Crop Leaf Photo (పంట ఆకు ఫోటో అప్‌లోడ్ చేయండి)", type=["jpg", "png", "jpeg"])
        if uploaded_file is not None:
            image = Image.open(uploaded_file)
            st.image(image, caption="Uploaded Crop Image", width=300)

    if st.button("🔍 Analyze with AI & Submit Report", type="primary"):
        if uploaded_file is not None and farmer_name:
            with st.spinner("AI Scanning Leaf Pixels & Checking Nearby Outbreaks..."):
                disease, recommendation, is_healthy = analyze_crop_image(image, crop_type, symptoms)
                
                conn = sqlite3.connect('agrisense.db')
                c = conn.cursor()
                
                if is_healthy:
                    risk_level = "None (Safe)"
                    nearby_count = 0
                else:
                    c.execute("SELECT COUNT(*) FROM reports WHERE location=? AND disease LIKE ?", (location, f"%{disease.split(' ')[0]}%"))
                    nearby_count = c.fetchone()[0]
                    
                    if nearby_count >= 2:
                        risk_level = "High"
                    elif nearby_count == 1:
                        risk_level = "Medium"
                    else:
                        risk_level = "Low"
                
                lat, lon = LOCATIONS[location]
                lat += random.uniform(-0.01, 0.01)
                lon += random.uniform(-0.01, 0.01)
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
                
                c.execute("INSERT INTO reports (farmer_name, location, lat, lon, crop_type, disease, risk_level, recommendation, timestamp) VALUES (?,?,?,?,?,?,?,?,?)",
                          (farmer_name, location, lat, lon, crop_type, disease, risk_level, recommendation, timestamp))
                conn.commit()
                conn.close()

                st.session_state.last_result = {
                    "disease": disease,
                    "risk_level": risk_level,
                    "nearby_count": nearby_count + 1,
                    "recommendation": recommendation,
                    "location": location,
                    "is_healthy": is_healthy
                }
        else:
            st.warning("⚠️ దయచేసి మీ పేరు ఎంటర్ చేసి, పంట ఆకు ఫోటో అప్‌లోడ్ చేయండి.")

    # రిజల్ట్ చూపించడం
    if st.session_state.last_result is not None:
        res = st.session_state.last_result
        st.divider()
        st.success(f"✅ AI Analysis Complete for {res['location']}!")
        res_col1, res_col2 = st.columns(2)
        with res_col1:
            st.metric("Crop Status / Issue (పంట స్థితి)", res["disease"])
            if res["is_healthy"]:
                st.success("🌿 Status: Healthy & Safe! ఎటువంటి తెగులు ప్రమాదం లేదు.")
            elif res["risk_level"] == "High":
                st.error(f"🚨 Priority Risk Score: {res['risk_level']} (ఈ ప్రాంతంలో ఇదే సమస్య {res['nearby_count']}వ సారి నమోదైంది - Outbreak Alert!)")
            elif res["risk_level"] == "Medium":
                st.warning(f"⚠️ Priority Risk Score: {res['risk_level']}")
            else:
                st.info(f"ℹ️ Priority Risk Score: {res['risk_level']}")
        
        with res_col2:
            st.markdown("### 💡 AI Actionable Recommendation:")
            st.write(res["recommendation"])

# ================= TAB 2: OFFICER DASHBOARD =================
with tab2:
    st.subheader("🗺️ Live Regional Outbreak Heatmap & Priority Alerts")
    
    conn = sqlite3.connect('agrisense.db')
    df = pd.read_sql_query("SELECT * FROM reports ORDER BY id DESC", conn)
    conn.close()

    m1, m2, m3 = st.columns(3)
    m1.metric("Total Reports (మొత్తం రిపోర్టులు)", len(df))
    m2.metric("High Risk Outbreaks (ప్రమాదకర ప్రాంతాలు)", len(df[df['risk_level'] == 'High']))
    m3.metric("Active Locations (ప్రాంతాలు)", df['location'].nunique())

    m = folium.Map(location=[16.95, 82.15], zoom_start=9)
