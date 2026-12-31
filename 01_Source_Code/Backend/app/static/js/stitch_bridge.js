(() => {
  "use strict";

  const CTX = window.__NEWNIVARAN_CONTEXT__ || {};
  const PAGE = CTX.page || "";
  const STORAGE_LANG = "nn_lang";
  const STORAGE_THEME = "nn_theme";
  const STORAGE_SENIOR = "nn_senior_mode";
  const STORAGE_ACTIVE_GID = "nn_active_grievance_id";
  const STORAGE_ACTIVE_WO = "nn_active_wo_id";
  const STORAGE_SETTINGS_PREFS = "nn_officer_prefs";
  const STORAGE_PENDING_NEXT = "nn_pending_next";
  const TALUKAS = [
    "Nanded", "Ardhapur", "Mudkhed", "Bhokar", "Biloli", "Degloor",
    "Kandhar", "Loha", "Naigaon", "Hadgaon", "Kinwat", "Mahur",
    "Dharmabad", "Umri", "Himayatnagar", "Mukhed"
  ];

  // Comprehensive 5-Language Lexicon: Marathi (mr), Hindi (hi), Hinglish (hg), Minglish (mg), English (en)
  const PHRASES = {
    "Speak Your Grievance. Watch AI & Officers Resolve It.": {
      mr: "तुमची तक्रार बोला. AI आणि अधिकारी ती सोडवतील.",
      hi: "अपनी शिकायत बोलें। AI और अधिकारी उसे हल करेंगे।",
      hg: "Apni shikayat bolein. AI aur Officers milkar ise turant solve karenge.",
      mg: "Tumchi takrar bola. AI ani Officers milun ti turant solve kartil."
    },
    "Voice or text in Marathi, Hindi, Hinglish, or English — zero forms, instant tracking, and mandatory human protection for sensitive cases.": {
      mr: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये आवाज किंवा मजकूर — कोणतेही मोठे फॉर्म नाहीत, त्वरित ट्रॅकिंग आणि संवेदनशील प्रकरणांसाठी पूर्ण गोपनीयता.",
      hi: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में आवाज़ या संदेश — कोई लंबा फॉर्म नहीं, तुरंत ट्रैकिंग और संवेदनशील मामलों की पूर्ण गोपनीयता।",
      hg: "Marathi, Hindi, Hinglish, Minglish ya English mein voice ya message bhejein — koi lamba form nahi, live tracking aur sensitive cases par poori privacy.",
      mg: "Marathi, Hindi, Hinglish, Minglish kinwa English madhe voice kinwa message pathva — kontahi lamba form nahi, live tracking ani sensitive cases var poorna privacy."
    },
    "Voice or text in Marathi, Hindi, Hinglish, Minglish, or English — zero forms, instant tracking, and mandatory human protection for sensitive cases.": {
      mr: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये आवाज किंवा मजकूर — कोणतेही मोठे फॉर्म नाहीत, त्वरित ट्रॅकिंग आणि संवेदनशील प्रकरणांसाठी पूर्ण गोपनीयता.",
      hi: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में आवाज़ या संदेश — कोई लंबा फॉर्म नहीं, तुरंत ट्रैकिंग और संवेदनशील मामलों की पूर्ण गोपनीयता।",
      hg: "Marathi, Hindi, Hinglish, Minglish ya English mein voice ya message bhejein — koi lamba form nahi, live tracking aur sensitive cases par poori privacy.",
      mg: "Marathi, Hindi, Hinglish, Minglish kinwa English madhe voice kinwa message pathva — kontahi lamba form nahi, live tracking ani sensitive cases var poorna privacy."
    },
    "Speak or type your civic grievance in Marathi, Hindi, Hinglish, or English — verified routing, live tracking, and accountable resolution.": {
      mr: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये तुमची नागरी तक्रार नोंदवा — अचूक विभाग वाटप, थेट ट्रॅकिंग आणि जबाबदार निवारण.",
      hi: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में अपनी नागरिक शिकायत दर्ज करें — सत्यापित विभाग रूटिंग, लाइव ट्रैकिंग और जवाबदेह समाधान।",
      hg: "Marathi, Hindi, Hinglish, Minglish ya English mein apni civic complaint register karein — sahi vibhag routing, live tracking aur pakka samadhan.",
      mg: "Marathi, Hindi, Hinglish, Minglish kinwa English madhe tumchi civic complaint register kara — achuk vibhag routing, live tracking ani pakke samadhan."
    },
    "Speak or type your civic grievance in Marathi, Hindi, Hinglish, Minglish, or English — verified routing, live tracking, and accountable resolution.": {
      mr: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये तुमची नागरी तक्रार नोंदवा — अचूक विभाग वाटप, थेट ट्रॅकिंग आणि जबाबदार निवारण.",
      hi: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में अपनी नागरिक शिकायत दर्ज करें — सत्यापित विभाग रूटिंग, लाइव ट्रैकिंग और जवाबदेह समाधान।",
      hg: "Marathi, Hindi, Hinglish, Minglish ya English mein apni civic complaint register karein — sahi vibhag routing, live tracking aur pakka samadhan.",
      mg: "Marathi, Hindi, Hinglish, Minglish kinwa English madhe tumchi civic complaint register kara — achuk vibhag routing, live tracking ani pakke samadhan."
    },
    "Hello! Speak or type your grievance in Marathi, Hindi, Hinglish, or English.": {
      mr: "नमस्कार! मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये तुमची तक्रार बोला किंवा लिहा.",
      hi: "नमस्ते! मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में अपनी शिकायत बोलें या लिखें।",
      hg: "Namaste! Apni shikayat Marathi, Hindi, Hinglish, Minglish ya English mein bolein ya type karein.",
      mg: "Namaskar! Tumchi takrar Marathi, Hindi, Hinglish, Minglish kinwa English madhe bola kinwa type kara."
    },
    "Hello! Speak or type your grievance in Marathi, Hindi, Hinglish, Minglish, or English.": {
      mr: "नमस्कार! मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये तुमची तक्रार बोला किंवा लिहा.",
      hi: "नमस्ते! मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में अपनी शिकायत बोलें या लिखें।",
      hg: "Namaste! Apni shikayat Marathi, Hindi, Hinglish, Minglish ya English mein bolein ya type karein.",
      mg: "Namaskar! Tumchi takrar Marathi, Hindi, Hinglish, Minglish kinwa English madhe bola kinwa type kara."
    },
    "Zero-form voice & text intake • Marathi / Hindi / Hinglish / Minglish / English": {
      mr: "विना-फॉर्म आवाज व मजकूर नोंदणी • मराठी / हिंदी / हिंग्लिश / मिंग्लिश / इंग्रजी",
      hi: "बिना-फॉर्म आवाज़ व संदेश पंजीकरण • मराठी / हिंदी / हिंग्लिश / मिंग्लिश / अंग्रेजी",
      hg: "Zero-form voice & text intake • Marathi / Hindi / Hinglish / Minglish / English",
      mg: "Bina-form voice & text intake • Marathi / Hindi / Hinglish / Minglish / English"
    },
    "Talk or type in Marathi, Hindi, Hinglish, Minglish, or English. Our Intake Agent structures your complaint and asks only what is missing.": {
      mr: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये बोला किंवा लिहा. आमचा सहाय्यक तुमची तक्रार नीट मांडतो.",
      hi: "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में बोलें या लिखें। हमारा सहायक आपकी शिकायत व्यवस्थित करता है।",
      hg: "Marathi, Hindi, Hinglish, Minglish ya English mein bolein ya type karein. Intake Agent aapki complaint ready kar deta hai.",
      mg: "Marathi, Hindi, Hinglish, Minglish kinwa English madhe bola kinwa type kara. Intake Agent tumchi takrar ready karto."
    },
    "NewNivaran": { mr: "न्यूनिवारण (NewNivaran)", hi: "न्यूनिवारण (NewNivaran)", hg: "NewNivaran", mg: "NewNivaran" },
    "Start Voice / Text Complaint": { mr: "आवाज / मजकूर तक्रार नोंदवा", hi: "आवाज़ / टेक्स्ट शिकायत दर्ज करें", hg: "Voice / Text Complaint Darj Karein", mg: "Voice / Text Takrar Darj Kara" },
    "File Complaint": { mr: "तक्रार नोंदवा", hi: "शिकायत दर्ज करें", hg: "Shikayat Darj Karein", mg: "Takrar Darj Kara" },
    "Track Ticket": { mr: "तक्रार ट्रॅक करा", hi: "शिकायत ट्रैक करें", hg: "Ticket Track Karein", mg: "Ticket Track Kara" },
    "Track Status": { mr: "स्थिती तपासा", hi: "स्थिति देखें", hg: "Status Dekhein", mg: "Status Paha" },
    "Track Live": { mr: "थेट ट्रॅक करा", hi: "लाइव ट्रैक करें", hg: "Live Track Karein", mg: "Live Track Kara" },
    "My Grievances": { mr: "माझ्या तक्रारी", hi: "मेरी शिकायतें", hg: "Meri Shikayatein", mg: "Mazhya Takrari" },
    "My Grievances & Saved Drafts": { mr: "माझ्या तक्रारी आणि मसुदे", hi: "मेरी शिकायतें और सहेजे गए ड्राफ्ट", hg: "Meri Shikayatein aur Saved Drafts", mg: "Mazhya Takrari ani Saved Drafts" },
    "Transparency": { mr: "पारदर्शकता", hi: "पारदर्शिता", hg: "Transparency (Pardarshita)", mg: "Transparency (Pardarshakta)" },
    "District Transparency": { mr: "जिल्हा पारदर्शकता", hi: "जिला पारदर्शिता", hg: "Jilha Transparency", mg: "Jilha Transparency" },
    "New Complaint": { mr: "नवीन तक्रार", hi: "नई शिकायत", hg: "Nayi Shikayat", mg: "Navin Takrar" },
    "Enter Citizen Portal": { mr: "नागरिक पोर्टलमध्ये प्रवेश करा", hi: "नागरिक पोर्टल में प्रवेश करें", hg: "Citizen Portal Kholein", mg: "Citizen Portal Ughada" },
    "Citizen Sign-In": { mr: "नागरिक लॉगिन", hi: "नागरिक साइन-इन", hg: "Citizen Sign-In", mg: "Citizen Sign-In" },
    "Citizen Sign In": { mr: "नागरिक लॉगिन", hi: "नागरिक साइन-इन", hg: "Citizen Sign In", mg: "Citizen Sign In" },
    "Citizen Sign-In & Registration": { mr: "नागरिक लॉगिन आणि नोंदणी", hi: "नागरिक साइन-इन और पंजीकरण", hg: "Citizen Sign-In aur Registration", mg: "Citizen Sign-In ani Nondani" },
    "Sign In / Register": { mr: "लॉगिन / नोंदणी", hi: "साइन-इन / पंजीकरण", hg: "Sign In / Register", mg: "Login / Nondni Kara" },
    "Sign In": { mr: "साइन इन करा", hi: "साइन इन करें", hg: "Sign In", mg: "Sign In Kara" },
    "New Citizen Register": { mr: "नवीन नागरिक नोंदणी", hi: "नया नागरिक पंजीकरण", hg: "Naya Citizen Register", mg: "Navin Citizen Nondani" },
    "Create Free Citizen Account": { mr: "मोफत नागरिक खाते तयार करा", hi: "निःशुल्क नागरिक खाता बनाएं", hg: "Free Citizen Account Banayein", mg: "Free Citizen Account Banva" },
    "Sign In & Open My Grievances": { mr: "लॉगिन करा आणि माझ्या तक्रारी पहा", hi: "साइन इन करें और मेरी शिकायतें देखें", hg: "Sign In aur Apni Shikayatein Dekhein", mg: "Sign In kara ani Mazhya Takrari Paha" },
    "Continue as Guest (No Sign-In Needed)": { mr: "पाहुणे म्हणून पुढे जा (लॉगिन शिवाय)", hi: "अतिथि के रूप में आगे बढ़ें", hg: "Guest ke roop mein aage badhein", mg: "Guest mhanun pudhe ja (Sign-In shivay)" },
    "Officer Sign-In": { mr: "अधिकारी लॉगिन", hi: "अधिकारी साइन इन", hg: "Officer Sign-In", mg: "Officer Sign-In" },
    "Officer Portal Login": { mr: "अधिकारी पोर्टल लॉगिन", hi: "अधिकारी पोर्टल लॉगिन", hg: "Officer Portal Login", mg: "Adhikari Portal Login" },
    "Officer Portal": { mr: "अधिकारी पोर्टल", hi: "अधिकारी पोर्टल", hg: "Officer Portal", mg: "Adhikari Portal" },
    "Officer Command": { mr: "अधिकारी कमांड सेंटर", hi: "अधिकारी कमांड सेंटर", hg: "Officer Command", mg: "Officer Command" },
    "Officer Command Portal": { mr: "अधिकारी कमांड पोर्टल", hi: "अधिकारी कमांड पोर्टल", hg: "Officer Command Portal", mg: "Officer Command Portal" },
    "Field Crew Portal": { mr: "फील्ड पथक पोर्टल", hi: "फ़ील्ड टीम पोर्टल", hg: "Field Crew Portal", mg: "Field Crew Portal" },
    "Field Worker Portal": { mr: "फील्ड वर्कर पोर्टल", hi: "फ़ील्ड वर्कर पोर्टल", hg: "Field Worker Portal", mg: "Field Worker Portal" },
    "Field Worker Sign-In": { mr: "फील्ड वर्कर लॉगिन", hi: "फ़ील्ड वर्कर साइन इन", hg: "Field Worker Sign-In", mg: "Field Worker Sign-In" },
    "Field Worker Dashboard": { mr: "फील्ड वर्कर डॅशबोर्ड", hi: "फ़ील्ड वर्कर डैशबोर्ड", hg: "Field Worker Dashboard", mg: "Field Worker Dashboard" },
    "Assigned Work Orders": { mr: "सोपवलेले कामाचे आदेश", hi: "सौंपे गए कार्य-आदेश", hg: "Mile Hue Work Orders", mg: "Dilele Work Orders" },
    "Work Order Details": { mr: "वर्क-ऑर्डर तपशील", hi: "कार्य-आदेश विवरण", hg: "Work Order Details", mg: "Work Order Details" },
    "Work Progress": { mr: "कामाची प्रगती", hi: "कार्य प्रगति", hg: "Kaam ki Progress", mg: "Kamachi Progress" },
    "Update Work Progress": { mr: "कामाची प्रगती अपडेट करा", hi: "कार्य प्रगति अपडेट करें", hg: "Kaam ki Progress Update Karein", mg: "Kamachi Progress Update Kara" },
    "Evidence Upload": { mr: "पुरावा अपलोड", hi: "प्रमाण अपलोड", hg: "Proof Photo Upload", mg: "Proof Photo Upload" },
    "Upload Repair Evidence & Completion Notes": { mr: "दुरुस्तीचा फोटो व काम पूर्ण नोंदी अपलोड करा", hi: "मरम्मत प्रमाण व कार्य पूर्ण टिप्पणी अपलोड करें", hg: "Repair Proof Photo aur Completion Note Upload Karein", mg: "Repair Proof Photo ani Completion Note Upload Kara" },
    "Work History": { mr: "कामाचा इतिहास", hi: "कार्य इतिहास", hg: "Kaam ki History", mg: "Kamachi History" },
    "Field Work History": { mr: "फील्ड कामाचा इतिहास", hi: "फ़ील्ड कार्य इतिहास", hg: "Field Work History", mg: "Field Kamachi History" },
    "Field Worker Sync": { mr: "फील्ड वर्कर थेट सिंक", hi: "फ़ील्ड वर्कर लाइव सिंक", hg: "Field Worker Live Sync", mg: "Field Worker Live Sync" },
    "Live Sync with Officer Command": { mr: "अधिकारी कमांडशी थेट जोडलेले", hi: "अधिकारी कमांड से लाइव सिंक", hg: "Officer Command se Live Sync", mg: "Officer Command sobat Live Sync" },
    "View All Work Orders": { mr: "सर्व कामाचे आदेश पहा", hi: "सभी कार्य-आदेश देखें", hg: "Sabhi Work Orders Dekhein", mg: "Sarva Work Orders Paha" },
    "Sign In to Field Dashboard": { mr: "फील्ड डॅशबोर्डवर लॉगिन करा", hi: "फ़ील्ड डैशबोर्ड में साइन इन करें", hg: "Field Dashboard mein Sign In Karein", mg: "Field Dashboard madhe Sign In Kara" },
    "Submit Proof & Mark Completed": { mr: "पुरावा पाठवा आणि काम पूर्ण नोंदवा", hi: "प्रमाण सबमिट करें और पूर्ण चिह्नित करें", hg: "Proof Submit aur Kaam Complete Mark Karein", mg: "Proof Submit karun Kaam Complete Mark Kara" },
    "Officer Sync View": { mr: "अधिकारी समन्वय दृश्य", hi: "अधिकारी सिंक दृश्य", hg: "Officer Sync View", mg: "Officer Sync View" },
    "Citizen Portal": { mr: "नागरिक पोर्टल", hi: "नागरिक पोर्टल", hg: "Citizen Portal", mg: "Citizen Portal" },
    "Citizen View": { mr: "नागरिक दृश्य", hi: "नागरिक दृश्य", hg: "Citizen View", mg: "Citizen View" },
    "Back to Citizen Portal": { mr: "नागरिक पोर्टलवर परत जा", hi: "नागरिक पोर्टल पर वापस जाएं", hg: "Citizen Portal par wapas jayein", mg: "Citizen Portal var parat ja" },
    "Back to Tracker": { mr: "ट्रॅकरवर परत जा", hi: "ट्रैकर पर वापस जाएं", hg: "Tracker par wapas jayein", mg: "Tracker var parat ja" },
    "Back to Queue": { mr: "रांगेवर परत जा", hi: "कतार पर वापस जाएं", hg: "Queue par wapas jayein", mg: "Queue var parat ja" },
    "Back to Radar": { mr: "रडारवर परत जा", hi: "रडार पर वापस जाएं", hg: "Radar par wapas jayein", mg: "Radar var parat ja" },
    "Back to Analytics": { mr: "विश्लेषणावर परत जा", hi: "विश्लेषण पर वापस जाएं", hg: "Analytics par wapas jayein", mg: "Analytics var parat ja" },
    "Back to Home": { mr: "मुख्य पृष्ठावर परत जा", hi: "मुख्य पृष्ठ पर वापस जाएं", hg: "Home par wapas jayein", mg: "Home var parat ja" },
    "Redressal Queue": { mr: "निवारण रांग", hi: "निवारण कतार", hg: "Shikayat Queue", mg: "Takrar Queue" },
    "Duplicate & SLA Radar": { mr: "समान प्रकरणे व SLA रडार", hi: "समान मामले व SLA रडार", hg: "Duplicate aur SLA Radar", mg: "Duplicate ani SLA Radar" },
    "District Map & Audit": { mr: "जिल्हा नकाशा व ऑडिट", hi: "जिला मानचित्र व ऑडिट", hg: "Jilha Map aur Audit", mg: "Jilha Map ani Audit" },
    "Policy Gate Rules": { mr: "धोरण नियम तपासणी", hi: "नीति नियम जाँच", hg: "Policy Gate Rules", mg: "Policy Gate Rules" },
    "Settings & Webhooks": { mr: "सेटिंग्ज व सूचना", hi: "सेटिंग्स व अलर्ट", hg: "Settings aur Alerts", mg: "Settings ani Alerts" },
    "Sign Out": { mr: "लॉग आउट करा", hi: "साइन आउट करें", hg: "Sign Out", mg: "Sign Out Kara" },
    "Inspect Case": { mr: "प्रकरण तपासा", hi: "मामले की जाँच करें", hg: "Case Check Karein", mg: "Case Check Kara" },
    "Dispute & Reopen Case": { mr: "तक्रार पुन्हा उघडा", hi: "विवाद / पुनः खोलें", hg: "Dispute aur Case Reopen Karein", mg: "Dispute ani Case Punha Ughada" },
    "Confirm Resolved & Rate": { mr: "काम पूर्ण — अभिप्राय द्या", hi: "समाधान की पुष्टि करें", hg: "Solve Confirm & Rate Karein", mg: "Solve Confirm ani Rate Kara" },
    "Confirm & Submit Ticket": { mr: "तपशील तपासून तक्रार नोंदवा", hi: "पुष्टि करें और शिकायत दर्ज करें", hg: "Confirm aur Ticket Submit Karein", mg: "Confirm karun Ticket Submit Kara" },
    "Submit Dispute & Reopen": { mr: "विवाद नोंदवून केस पुन्हा उघडा", hi: "विवाद दर्ज करें और पुनः खोलें", hg: "Dispute Submit aur Reopen Karein", mg: "Dispute Submit karun Reopen Kara" },
    "Confirm Closed & Return Home": { mr: "निराकरण निश्चित करून घरी जा", hi: "समाधान की पुष्टि करें और मुख्य पृष्ठ पर जाएं", hg: "Confirm aur Home par Jayein", mg: "Confirm karun Home var Ja" },
    "Sign in to Command Center": { mr: "अधिकारी कमांड सेंटर लॉगिन", hi: "अधिकारी कमांड सेंटर साइन इन", hg: "Command Center mein Sign In Karein", mg: "Command Center madhe Sign In Kara" },
    "Public District Transparency & SLA Charters": { mr: "सार्वजनिक जिल्हा पारदर्शकता व SLA चार्टर", hi: "सार्वजनिक जिला पारदर्शिता एवं SLA चार्टर", hg: "District Transparency aur SLA Charters", mg: "Jilha Transparency ani SLA Charters" },
    "Officer Triage & Redressal Queue": { mr: "अधिकारी निवारण रांग", hi: "अधिकारी निवारण कतार", hg: "Officer Triage aur Redressal Queue", mg: "Officer Triage ani Takrar Queue" },
    "Duplicate Clusters & Proactive SLA Radar": { mr: "समान तक्रार समूह व SLA रडार", hi: "समान मामले समूह और SLA रडार", hg: "Duplicate Clusters aur SLA Radar", mg: "Duplicate Clusters ani SLA Radar" },
    "District GIS Hotspot Map, Analytics & Global Audit": { mr: "जिल्हा नकाशा, विश्लेषण व ऑडिट", hi: "जिला मानचित्र, विश्लेषण व ऑडिट", hg: "Jilha Hotspot Map aur Audit", mg: "Jilha Hotspot Map ani Audit" },
    "Category Master & Deterministic Policy Gate Rules": { mr: "कॅटेगरी मास्टर आणि धोरण नियम", hi: "श्रेणी मास्टर और नीति नियम", hg: "Category Master aur Policy Rules", mg: "Category Master ani Policy Rules" },
    "Officer Profile, Alerts & Webhook Settings": { mr: "अधिकारी प्रोफाइल आणि अलर्ट सेटिंग्ज", hi: "अधिकारी प्रोफ़ाइल एवं अलर्ट सेटिंग्स", hg: "Officer Profile aur Alert Settings", mg: "Officer Profile ani Alert Settings" },
    "Dispute & Reopen Grievance": { mr: "तक्रार विवाद आणि पुन्हा उघडणे", hi: "शिकायत विवाद व पुनः खोलें", hg: "Shikayat Dispute & Reopen Karein", mg: "Takrar Dispute & Punha Ughada" },
    "Confirm Resolution & Rate": { mr: "निवारण पुष्टी व रेटिंग", hi: "समाधान पुष्टि एवं रेटिंग", hg: "Samadhan Confirm aur Rate Karein", mg: "Samadhan Confirm ani Rate Kara" },
    "Active Departments": { mr: "सक्रिय विभाग", hi: "सक्रिय विभाग", hg: "Chalu Vibhag (Depts)", mg: "Chalu Vibhag (Depts)" },
    "Resolved Cases": { mr: "सोडवलेली प्रकरणे", hi: "निस्तारित मामले", hg: "Solve Hue Cases", mg: "Solve Zalele Cases" },
    "Active Open Cases": { mr: "सुरू असलेली प्रकरणे", hi: "सक्रिय मामले", hg: "Chalu Open Cases", mg: "Chalu Open Cases" },
    "Protected Cases": { mr: "संरक्षित प्रकरणे", hi: "सुरक्षित मामले", hg: "Protected Cases", mg: "Protected Cases" },
    "No Water Supply": { mr: "पाणीपुरवठा बंद", hi: "पानी की आपूर्ति नहीं", hg: "Paani Nahi Aa Raha", mg: "Pani Yet Nahi Aahe" },
    "Damaged Road": { mr: "खराब रस्ता / खड्डे", hi: "टूटी सड़क / गड्ढे", hg: "Road Kharab / Khadde", mg: "Rasta Kharab / Khadde" },
    "Exposed Wire": { mr: "उघडी विजेची तार", hi: "खुला बिजली का तार", hg: "Khula Bijli ka Taar", mg: "Ughti Vijechi Wire" },
    "Confidential Report": { mr: "गोपनीय तक्रार", hi: "गोपनीय शिकायत", hg: "Confidential Report", mg: "Gopaniya Takrar" },
    "Speak Naturally": { mr: "सहजपणे बोला", hi: "स्वाभाविक रूप से बोलें", hg: "Apni Bhasha mein Bolein", mg: "Tumchya Bhashet Bola" },
    "Humans Guard Sensitive Cases": { mr: "संवेदनशील प्रकरणांवर अधिकारी सुरक्षा", hi: "संवेदनशील मामलों की मानव सुरक्षा", hg: "Sensitive Cases par Officer Guard", mg: "Sensitive Cases var Officer Guard" },
    "Real-Time Transparency": { mr: "थेट पारदर्शकता", hi: "रियल-टाइम पारदर्शिता", hg: "Live Transparency", mg: "Live Transparency" },
    "Submitted": { mr: "नोंदवली", hi: "दर्ज", hg: "Darj (Submitted)", mg: "Nondavli (Submitted)" },
    "Policy Held": { mr: "धोरण तपासणीसाठी राखीव", hi: "नीति जांच हेतु रोका गया", hg: "Policy Review Hold", mg: "Policy Review Hold" },
    "In Progress": { mr: "काम सुरू आहे", hi: "प्रगति पर", hg: "Kaam Chalu Hai", mg: "Kaam Chalu Aahe" },
    "Resolved": { mr: "सोडवलेली", hi: "समाधान हो गया", hg: "Solve Ho Gaya", mg: "Solve Zali" },
    "Closed": { mr: "बंद केली", hi: "बंद", hg: "Band Kiya Gaya", mg: "Band Keli" },
    "Disputed": { mr: "पुन्हा उघडलेली", hi: "विवादित / पुनः खोला गया", hg: "Disputed / Reopen", mg: "Disputed / Punha Ughadli" },
    "PII Masked": { mr: "ओळख गोपनीय", hi: "पहचान गोपनीय", hg: "Identity Masked", mg: "Olakh Gopaniya (Masked)" },
    "Identity Masked": { mr: "ओळख गोपनीय", hi: "पहचान गोपनीय", hg: "Identity Masked", mg: "Olakh Gopaniya (Masked)" },
    "Sensitive & Masked": { mr: "संवेदनशील व गोपनीय", hi: "संवेदनशील व गोपनीय", hg: "Sensitive & Masked", mg: "Sensitive & Masked" },
    "Cancel": { mr: "रद्द करा", hi: "रद्द करें", hg: "Cancel", mg: "Radda Kara (Cancel)" },
    "Send": { mr: "पाठवा", hi: "भेजें", hg: "Bhejein", mg: "Pathva" },
    "Read Aloud": { mr: "ऐकून घ्या", hi: "सुनें", hg: "Awaaz mein Sunein", mg: "Awaaz Madhe Aika" },
    "Stop Reading": { mr: "वाचन थांबवा", hi: "पढ़ना रोकें", hg: "Bolna Rokein", mg: "Vachan Thambva" },
    "A+ Senior": { mr: "A+ मोठे अक्षर", hi: "A+ बड़ा टेक्स्ट", hg: "A+ Bada Text", mg: "A+ Mothe Akshar" },
    "Start Recording": { mr: "रेकॉर्डिंग सुरू करा", hi: "रिकॉर्डिंग शुरू करें", hg: "Mic Recording Shuru Karein", mg: "Mic Recording Suru Kara" },
    "Stop Recording": { mr: "रेकॉर्डिंग थांबवा", hi: "रिकॉर्डिंग रोकें", hg: "Recording Rokein", mg: "Recording Thambva" },
    "Record Again": { mr: "पुन्हा रेकॉर्ड करा", hi: "फिर से रिकॉर्ड करें", hg: "Phir se Record Karein", mg: "Punha Record Kara" },
    "Record Voice": { mr: "आवाज रेकॉर्ड करा", hi: "आवाज़ रिकॉर्ड करें", hg: "Awaaz Record Karein", mg: "Awaaz Record Kara" },
    "Use Transcript in Draft": { mr: "मजकूर अर्जात वापरा", hi: "टेक्स्ट ड्राफ्ट में भेजें", hg: "Ye Text Complaint mein Use Karein", mg: "Ha Text Draft Madhe Use Kara" },
    "Speak clearly about the issue & landmark": { mr: "समस्या आणि जवळची खूण स्पष्ट सांगा", hi: "समस्या और नज़दीकी स्थान स्पष्ट बोलें", hg: "Apni problem aur paas ka landmark clearly bolein", mg: "Tumchi problem ani javalcha landmark clear bola" },
    "Resolution Status": { mr: "निराकरण स्थिती", hi: "निस्तारण स्थिति", hg: "Resolution Status", mg: "Nivaran Status" },
    "Citizen Summary": { mr: "नागरिक सारांश", hi: "नागरिक सारांश", hg: "Citizen Summary", mg: "Citizen Summary" },
    "Assessment & Attached Evidence": { mr: "तक्रार सारांश व जोडलेले पुरावे", hi: "शिकायत सारांश व संलग्न प्रमाण", hg: "Complaint Summary aur Attached Evidence", mg: "Takrar Summary ani Attached Evidence" },
    "Citizen Updates & Alert Log": { mr: "नागरिक अद्यतने व सूचना", hi: "नागरिक अपडेट एवं सूचनाएं", hg: "Citizen Updates aur Alerts", mg: "Citizen Updates ani Alerts" },
    "Are you satisfied with the repair?": { mr: "दुरुस्तीच्या कामावर तुम्ही समाधानी आहात का?", hi: "क्या आप मरम्मत कार्य से संतुष्ट हैं?", hg: "Kya aap kaam se santusht hain?", mg: "Tumhi repair kamavar samadhani aahat ka?" },
    "Policy Gate Safety Verification": { mr: "धोरण सुरक्षा नियम तपासणी", hi: "नीति सुरक्षा नियम सत्यापन", hg: "Policy Gate Safety Check", mg: "Policy Gate Safety Check" },
    "Run Safety Probe": { mr: "सुरक्षा तपासणी चालवा", hi: "सुरक्षा जांच चलाएं", hg: "Safety Check Chalayein", mg: "Safety Check Chalva" },
    "Dispatch Work Order": { mr: "वर्क-ऑर्डर पाठवा", hi: "कार्य-आदेश भेजें", hg: "Work Order Bhejein", mg: "Work Order Pathva" },
    "Save & Dispatch Work Order": { mr: "जतन करून वर्क-ऑर्डर पाठवा", hi: "सहेजें और कार्य-आदेश भेजें", hg: "Save & Work Order Dispatch Karein", mg: "Save karun Work Order Pathva" },
    "Dispatch Work Order & Send Alert": { mr: "वर्क-ऑर्डर व सूचना पाठवा", hi: "कार्य-आदेश व सूचना भेजें", hg: "Work Order aur Alert Bhejein", mg: "Work Order ani Alert Pathva" },
    "Sign In Required for Personal Grievances": { mr: "वैयक्तिक तक्रारी पाहण्यासाठी लॉगिन आवश्यक", hi: "व्यक्तिगत शिकायतों के लिए साइन-इन आवश्यक है", hg: "Apni complaints dekhne ke liye Sign In karein", mg: "Tumchya takrari pahanyasathi Sign In kara" },
    "Citizen personal data and drafts are encrypted at rest and hidden from public access.": { mr: "नागरिकांचा वैयक्तिक डेटा आणि मसुदे एन्क्रिप्टेड व पूर्णतः गोपनीय ठेवले जातात.", hi: "नागरिक का व्यक्तिगत डेटा और ड्राफ्ट एन्क्रिप्टेड और सार्वजनिक पहुंच से छिपे रहते हैं।", hg: "Aapka personal data aur drafts poori tarah encrypted aur safe rehte hain.", mg: "Tumcha personal data ani drafts poornapane encrypted ani safe rahatat." },
    "No grievances filed under this encrypted account yet.": { mr: "या एन्क्रिप्टेड खात्यात अद्याप कोणतीही तक्रार नोंदवलेली नाही.", hi: "इस एन्क्रिप्टेड खाते में अभी तक कोई शिकायत दर्ज नहीं की गई है।", hg: "Is account mein abhi tak koi shikayat darj nahi hui hai.", mg: "Ya account madhe ajun kontihi takrar nondavli nahi aahe." },
    "Confirm & Dispatch Crew": { mr: "निश्चित करून पथक पाठवा", hi: "पुष्टि करें और दल भेजें", hg: "Confirm aur Crew Bhejein", mg: "Confirm karun Crew Pathva" },
    "Ticket Draft Summary": { mr: "तक्रार मसुदा सारांश", hi: "शिकायत ड्राफ्ट सारांश", hg: "Ticket Draft Summary", mg: "Ticket Draft Summary" },
    "Light · River Daylight": { mr: "प्रकाश · नदी थीम", hi: "लाइट · रिवर थीम", hg: "Light · River Daylight", mg: "Light · River Daylight" },
    "Light · Saffron Sunrise": { mr: "प्रकाश · भगवी सकाळ", hi: "लाइट · सैफ्रॉन थीम", hg: "Light · Saffron Sunrise", mg: "Light · Saffron Sunrise" },
    "Dark · Midnight Indigo": { mr: "गडद · मध्यरात्र निळी", hi: "डार्क · मिडनाइट इंडिगो", hg: "Dark · Midnight Indigo", mg: "Dark · Midnight Indigo" },
    "Dark · Emerald Aurora": { mr: "गडद · पाचू रात्र", hi: "डार्क · एमराल्ड रात्र", hg: "Dark · Emerald Aurora", mg: "Dark · Emerald Aurora" },
    "Nanded District Interactive Map & Taluka Selector": { mr: "नांदेड जिल्हा मूळ नकाशा व तालुका निवड", hi: "नांदेड़ जिला मूल मानचित्र और तालुका चयन", hg: "Nanded Jilha Map aur Taluka Chunein", mg: "Nanded Jilha Map ani Taluka Nivda" },
    "Analyze & Submit Voice Complaint": { mr: "तपासून आवाज तक्रार नोंदवा", hi: "जाँचें और आवाज़ शिकायत दर्ज करें", hg: "AI Check aur Voice Complaint Submit Karein", mg: "AI Check karun Voice Takrar Submit Kara" },
    "No Live Cases Yet": { mr: "अद्याप थेट तक्रार नाही", hi: "अभी कोई लाइव शिकायत नहीं", hg: "Abhi Koi Live Case Nahi", mg: "Ajun Kontahi Live Case Nahi" },
    "After Repair / Field Site Images (Direct to Citizen Grievance)": { mr: "दुरुस्ती / घटनास्थळाचे फोटो (थेट नागरिकाच्या तक्रारीत)", hi: "मरम्मत / साइट के फोटो (सीधे नागरिक शिकायत में)", hg: "Repair / Site Photos (Seedhe Citizen Shikayat Mein)", mg: "Repair / Site Photos (Thet Citizen Takrarit)" },
    "Choose Site Images (JPG/PNG/WEBP)": { mr: "घटनास्थळाचे फोटो निवडा (JPG/PNG/WEBP)", hi: "साइट के फोटो चुनें (JPG/PNG/WEBP)", hg: "Site Photos Chunein (JPG/PNG/WEBP)", mg: "Site Photos Nivda (JPG/PNG/WEBP)" },
    "Capture Geo-Tagged Site Photo": { mr: "जिओ-टॅग केलेला साइट फोटो काढा", hi: "जियो-टैग साइट फोटो खींचें", hg: "Geo-Tagged Site Photo Khichein", mg: "Geo-Tagged Site Photo Kadha" },
    "Notes Sent Directly to Citizen Grievance": { mr: "नागरिकाच्या तक्रारीवर थेट पाठवायची नोंद", hi: "नागरिक की शिकायत पर सीधे भेजी जाने वाली टिप्पणी", hg: "Citizen Shikayat Par Seedhe Bhejne Wala Note", mg: "Citizen Takrarivar Thet Pathvaychi Note" },
    "Mark Work Order Completed too": { mr: "कामाचा आदेशही पूर्ण म्हणून नोंदवा", hi: "कार्य-आदेश को भी पूर्ण चिह्नित करें", hg: "Work Order Bhi Complete Mark Karein", mg: "Work Order Pan Complete Mark Kara" },
    "Attach Directly to Citizen Grievance": { mr: "थेट नागरिकाच्या तक्रारीत जोडा", hi: "सीधे नागरिक की शिकायत में जोड़ें", hg: "Seedhe Citizen Shikayat Mein Jodein", mg: "Thet Citizen Takrarit Joda" },
    "Direct from Field Worker": { mr: "थेट फील्ड वर्कर कडून", hi: "सीधे फ़ील्ड वर्कर से", hg: "Seedhe Field Worker Se", mg: "Thet Field Worker Kadoon" },
    "Department Directory • Click to File Directly": { mr: "विभाग निर्देशिका • थेट तक्रारीसाठी क्लिक करा", hi: "विभाग निर्देशिका • सीधे शिकायत हेतु क्लिक करें", hg: "Vibhag Directory • Seedhe Complaint Karein", mg: "Vibhag Yadi • Thet Takrarisathi Click Kara" },
    "Choose a Department to File Grievance": { mr: "तक्रार नोंदवण्यासाठी विभाग निवडा", hi: "शिकायत दर्ज करने के लिए विभाग चुनें", hg: "Complaint Darj Karne ke Liye Vibhag Chunein", mg: "Takrar Nondavnyasathi Vibhag Nivda" },
    "Click any department below — it opens the grievance box with that department selected so you just share your problem and area.": { mr: "खालीलपैकी कोणत्याही विभागावर क्लिक करा — त्या विभागासह तक्रार पेटी उघडेल, तुम्हाला फक्त तुमची समस्या आणि परिसर सांगावा लागेल.", hi: "नीचे किसी भी विभाग पर क्लिक करें — वह विभाग पहले से चयनित होकर शिकायत पृष्ठ खुलेगा, आपको केवल समस्या और क्षेत्र बताना होगा।", hg: "Niche kisi bhi department par click karein — woh department pehle se select hokar complaint page khulega, aapko sirf problem aur area batana hoga.", mg: "Khalil konatyahi vibhagavar click kara — to vibhag select houn takrar page ughadel, tumhala fakt problem ani area sangava lagel." },
    "File in Department": { mr: "या विभागात तक्रार नोंदवा", hi: "इस विभाग में शिकायत करें", hg: "Is Vibhag mein Shikayat Karein", mg: "Ya Vibhagat Takrar Kara" },
    "Selected Department": { mr: "निवडलेला विभाग", hi: "चयनित विभाग", hg: "Chuna Hua Vibhag (Department)", mg: "Nivadlela Vibhag (Department)" },
    "Auto-detect department...": { mr: "विभाग आपोआप ओळखा...", hi: "विभाग स्वतः पहचानें...", hg: "Vibhag apne aap chunein...", mg: "Vibhag apoap olkha..." },
    "Department Selected — Just type or speak your problem and area below.": { mr: "विभाग निवडला आहे — आता खाली फक्त तुमची समस्या व परिसर बोला किंवा लिहा.", hi: "विभाग चयनित है — अब नीचे केवल अपनी समस्या और क्षेत्र बोलें या लिखें।", hg: "Department Select ho gaya hai — ab sirf apni problem aur area niche bolein ya likhein.", mg: "Department Select zale aahe — aata khali fakt tumchi problem ani area bola kinwa liha." },
    "Pause": { mr: "थांबवा", hi: "रोकें", hg: "Rokein", mg: "Thambva" },
    "Resume": { mr: "सुरू करा", hi: "चलाएं", hg: "Chalayein", mg: "Suru Kara" },
    "Change": { mr: "बदला", hi: "बदलें", hg: "Badlein", mg: "Badla" },
    "Chat with NIVA": { mr: "निवा (NIVA) शी बोला", hi: "निवा (NIVA) से बात करें", hg: "NIVA se Chat Karein", mg: "NIVA sobat Chat Kara" },
    "Speak with NIVA": { mr: "निवा (NIVA) शी आवाजात बोला", hi: "निवा (NIVA) से बोलकर पूछें", hg: "NIVA se Mic par Bolein", mg: "NIVA sobat Mic var Bola" },
    "Jago Nagrik Jago": { mr: "जागो नागरिक जागो", hi: "जागो नागरिक जागो", hg: "Jago Nagrik Jago", mg: "Jago Nagrik Jago" },
    "We are here to solve your grievances": { mr: "आम्ही तुमच्या तक्रारींचे निवारण करण्यासाठी सदैव तत्पर आहोत", hi: "हम आपकी शिकायतों का समाधान करने के लिए यहाँ हैं", hg: "Hum aapki sabhi shikayaton ka hal karne ke liye yahan hain", mg: "Amhi tumchya takrarincha nivaran karanyasathi ithe aahot" },
    "Register Grievance": { mr: "तक्रार नोंदवा", hi: "शिकायत दर्ज करें", hg: "Complaint Register Karein", mg: "Takrar Register Kara" },
    "Track Your Grievance": { mr: "तक्रार ट्रॅक करा", hi: "शिकायत ट्रैक करें", hg: "Shikayat Track Karein", mg: "Takrar Track Kara" },
    "Upload Geo-Proof": { mr: "जिओ-पुरावा जोडा", hi: "जियो-प्रमाण अपलोड करें", hg: "Geo-Photo Upload Karein", mg: "Geo-Photo Upload Kara" },
    "Register": { mr: "नोंदवा", hi: "दर्ज करें", hg: "Register", mg: "Register Kara" },
    "Track Now": { mr: "आत्ता ट्रॅक करा", hi: "अभी ट्रैक करें", hg: "Abhi Track Karein", mg: "Aata Track Kara" },
    "Open Studio": { mr: "स्टुडिओ उघडा", hi: "स्टूडियो खोलें", hg: "Studio Kholein", mg: "Studio Ughada" }
  };

  const TERM_MAP = {
    mr: [
      [/\bNanded\b/gi, "नांदेड"], [/\bBhokar\b/gi, "भोकर"], [/\bKinwat\b/gi, "किनवट"],
      [/\bDegloor\b/gi, "देगलूर"], [/\bHadgaon\b/gi, "हदगाव"], [/\bKandhar\b/gi, "कंधार"],
      [/\bMukhed\b/gi, "मुखेड"], [/\bBiloli\b/gi, "बिलोली"], [/\bLoha\b/gi, "लोहा"],
      [/\bNaigaon\b/gi, "नायगाव"], [/\bMudkhed\b/gi, "मुदखेड"], [/\bArdhapur\b/gi, "अर्धापूर"],
      [/\bDharmabad\b/gi, "धर्माबाद"], [/\bMahur\b/gi, "माहूर"], [/\bUmri\b/gi, "उमरी"],
      [/\bHimayatnagar\b/gi, "हिमायतनगर"], [/\bAll Tickets\b/gi, "सर्व तक्रारी"],
      [/\bLow Confidence\b/gi, "कमी खात्री"], [/\bDisputed \/ Reopened\b/gi, "वादग्रस्त / पुन्हा उघडलेले"],
      [/\bGrievances\b/gi, "तक्रारी"], [/\bComplaints\b/gi, "तक्रारी"], [/\bDepartment\b/gi, "विभाग"],
      [/\bCategories\b/gi, "श्रेण्या"], [/\bPrivacy-Protected\b/gi, "गोपनीयता-संरक्षित"],
      [/\bTaluka\b/gi, "तालुका"], [/\bPriority\b/gi, "प्राधान्य"], [/\bStatus\b/gi, "स्थिती"],
      [/\bCategory\b/gi, "श्रेणी"], [/\bCode\b/gi, "कोड"], [/\bDept\b/gi, "विभाग"],
      [/\bSensitive\b/gi, "संवेदनशील"], [/\bAuto-Close Allowed\b/gi, "स्वयंचलित बंद परवानगी"],
      [/\bMandatory Sensitive\b/gi, "अनिवार्य संवेदनशील"], [/\bIdentity Hidden\b/gi, "ओळख लपवलेली"],
      [/\bStrictly Blocked\b/gi, "पूर्णतः प्रतिबंधित"], [/\bAllowed\b/gi, "परवानगी"],
      [/\bActor\b/gi, "कर्ता"], [/\bTicket\b/gi, "तक्रार"], [/\bConfidence\b/gi, "खात्री"],
      [/\bdays\b/gi, "दिवस"], [/\bResolved\b/gi, "निराकरण झाले"], [/\bOpen\b/gi, "सुरू"],
      [/\bEscalate\b/gi, "वरिष्ठांकडे पाठवा"], [/\bOfficial Email\b/gi, "अधिकृत ईमेल"],
      [/\bPassword\b/gi, "पासवर्ड"], [/\bMobile Number\b/gi, "मोबाईल क्रमांक"],
      [/\bFull Name\b/gi, "पूर्ण नाव"], [/\bWork Order\b/gi, "कामाचा आदेश"],
      [/\bWORK_COMPLETED\b/g, "काम पूर्ण"], [/\bEN_ROUTE\b/g, "रस्त्यावर"],
      [/\bON_SITE\b/g, "घटनास्थळी"], [/\bACCEPTED\b/g, "स्वीकारले"], [/\bASSIGNED\b/g, "नेमले"]
    ],
    hi: [
      [/\bNanded\b/gi, "नांदेड़"], [/\bBhokar\b/gi, "भोकर"], [/\bKinwat\b/gi, "किनवट"],
      [/\bDegloor\b/gi, "देगलूर"], [/\bHadgaon\b/gi, "हदगांव"], [/\bKandhar\b/gi, "कंधार"],
      [/\bMukhed\b/gi, "मुखेड़"], [/\bBiloli\b/gi, "बिलोली"], [/\bLoha\b/gi, "लोहा"],
      [/\bNaigaon\b/gi, "नायगांव"], [/\bMudkhed\b/gi, "मुदखेड़"], [/\bArdhapur\b/gi, "अर्धापुर"],
      [/\bDharmabad\b/gi, "धर्माबाद"], [/\bMahur\b/gi, "माहूर"], [/\bUmri\b/gi, "उमरी"],
      [/\bHimayatnagar\b/gi, "हिमायतनगर"], [/\bAll Tickets\b/gi, "सभी शिकायतें"],
      [/\bLow Confidence\b/gi, "कम विश्वास"], [/\bDisputed \/ Reopened\b/gi, "विवादित / पुनः खुले"],
      [/\bGrievances\b/gi, "शिकायतें"], [/\bComplaints\b/gi, "शिकायतें"], [/\bDepartment\b/gi, "विभाग"],
      [/\bCategories\b/gi, "श्रेणियाँ"], [/\bPrivacy-Protected\b/gi, "गोपनीयता-सुरक्षित"],
      [/\bTaluka\b/gi, "तालुका"], [/\bPriority\b/gi, "प्राथमिकता"], [/\bStatus\b/gi, "स्थिति"],
      [/\bCategory\b/gi, "श्रेणी"], [/\bCode\b/gi, "कोड"], [/\bDept\b/gi, "विभाग"],
      [/\bSensitive\b/gi, "संवेदनशील"], [/\bAuto-Close Allowed\b/gi, "स्वतः बंद अनुमति"],
      [/\bMandatory Sensitive\b/gi, "अनिवार्य संवेदनशील"], [/\bIdentity Hidden\b/gi, "पहचान गोपनीय"],
      [/\bStrictly Blocked\b/gi, "पूर्णतः प्रतिबंधित"], [/\bAllowed\b/gi, "अनुमत"],
      [/\bActor\b/gi, "कर्ता"], [/\bTicket\b/gi, "शिकायत"], [/\bConfidence\b/gi, "विश्वास"],
      [/\bdays\b/gi, "दिन"], [/\bResolved\b/gi, "समाधान हो गया"], [/\bOpen\b/gi, "खुला"],
      [/\bEscalate\b/gi, "उच्च अधिकारी को भेजें"], [/\bOfficial Email\b/gi, "आधिकारिक ईमेल"],
      [/\bPassword\b/gi, "पासवर्ड"], [/\bMobile Number\b/gi, "मोबाइल नंबर"],
      [/\bFull Name\b/gi, "पूरा नाम"], [/\bWork Order\b/gi, "कार्य-आदेश"],
      [/\bWORK_COMPLETED\b/g, "कार्य पूर्ण"], [/\bEN_ROUTE\b/g, "रास्ते में"],
      [/\bON_SITE\b/g, "साइट पर"], [/\bACCEPTED\b/g, "स्वीकृत"], [/\bASSIGNED\b/g, "सौंपा गया"]
    ],
    hg: [
      [/\bAll Tickets\b/gi, "Sabhi Shikayatein"],
      [/\bLow Confidence\b/gi, "Kam Confidence"],
      [/\bDisputed \/ Reopened\b/gi, "Reopened Cases"],
      [/\bGrievances\b/gi, "Shikayatein"],
      [/\bGrievance\b/gi, "Shikayat"],
      [/\bComplaints\b/gi, "Shikayatein"],
      [/\bDepartment\b/gi, "Vibhag (Dept)"],
      [/\bPriority\b/gi, "Prathmikta (Priority)"],
      [/\bStatus\b/gi, "Sthiti (Status)"],
      [/\bCategory\b/gi, "Shreni (Category)"],
      [/\bMandatory Sensitive\b/gi, "Zaroori Sensitive"],
      [/\bIdentity Hidden\b/gi, "Identity Chhupayi Gayi"],
      [/\bStrictly Blocked\b/gi, "Poori Tarah Blocked"],
      [/\bFull Name\b/gi, "Poora Naam"],
      [/\bMobile Number\b/gi, "Mobile Number"],
      [/\bdays\b/gi, "din"],
      [/\bWORK_COMPLETED\b/g, "Kaam Poora Hua"],
      [/\bEN_ROUTE\b/g, "Crew Raste Mein"],
      [/\bON_SITE\b/g, "Crew Site Par"],
      [/\bACCEPTED\b/g, "Order Accept Hua"],
      [/\bASSIGNED\b/g, "Crew ko Assign Hua"]
    ],
    mg: [
      [/\bAll Tickets\b/gi, "Sarva Takrari"],
      [/\bLow Confidence\b/gi, "Kami Confidence"],
      [/\bDisputed \/ Reopened\b/gi, "Reopened Cases"],
      [/\bGrievances\b/gi, "Takrari"],
      [/\bGrievance\b/gi, "Takrar"],
      [/\bComplaints\b/gi, "Takrari"],
      [/\bDepartment\b/gi, "Vibhag (Dept)"],
      [/\bPriority\b/gi, "Prathmikta (Priority)"],
      [/\bStatus\b/gi, "Sthiti (Status)"],
      [/\bCategory\b/gi, "Prakar (Category)"],
      [/\bMandatory Sensitive\b/gi, "Garjeche Sensitive"],
      [/\bIdentity Hidden\b/gi, "Olakh Lapavleli"],
      [/\bStrictly Blocked\b/gi, "Poornapane Blocked"],
      [/\bFull Name\b/gi, "Poorna Naav"],
      [/\bMobile Number\b/gi, "Mobile Number"],
      [/\bdays\b/gi, "divas"],
      [/\bWORK_COMPLETED\b/g, "Kaam Poorna Zale"],
      [/\bEN_ROUTE\b/g, "Crew Rastyavar"],
      [/\bON_SITE\b/g, "Crew Site Var"],
      [/\bACCEPTED\b/g, "Order Accept Zala"],
      [/\bASSIGNED\b/g, "Crew la Assign Zala"]
    ]
  };

  const ORIGINALS = new WeakMap();
  const ATTR_ORIGINALS = new WeakMap();
  const BASE_TITLE = document.title;
  let _translating = false;

  const esc = (v) =>
    String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  const qs = (sel, root = document) => root.querySelector(sel);
  const qsa = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function normalizeLangCode(raw) {
    const v = String(raw || "en").trim().toLowerCase();
    if (v === "hl" || v === "hg" || v === "hinglish") return "hg";
    if (v === "ml" || v === "mg" || v === "minglish") return "mg";
    if (v.startsWith("mr")) return "mr";
    if (v.startsWith("hi")) return "hi";
    return "en";
  }

  const getLang = () => normalizeLangCode(localStorage.getItem(STORAGE_LANG) || "en");

  function translateTextString(raw, lang) {
    if (window.NewNivaranI18n?.translateText) return window.NewNivaranI18n.translateText(raw, lang);
    if (lang === "en" || !raw) return raw;
    const trimmed = raw.trim();
    if (!trimmed) return raw;
    if (/^(GRV-|D\d{3}|C\d{3}|INC-|WO-|FW-|OFF-|[0-9.:/%+-]+)$/i.test(trimmed)) return raw;
    if (PHRASES[trimmed]?.[lang]) {
      return raw.replace(trimmed, PHRASES[trimmed][lang]);
    }
    let out = raw;
    for (const [k, map] of Object.entries(PHRASES)) {
      if (out.includes(k) && map[lang]) out = out.replace(k, map[lang]);
    }
    for (const [rx, rep] of TERM_MAP[lang] || []) {
      out = out.replace(rx, rep);
    }
    return out;
  }

  function translateAllDom(lang) {
    if (window.NewNivaranI18n?.translateAll) {
      if (_translating) return;
      _translating = true;
      try { window.NewNivaranI18n.translateAll(lang); } finally { _translating = false; }
      return;
    }
    if (_translating) return;
    _translating = true;
    try {
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
      let node;
      while ((node = walker.nextNode())) {
        const parent = node.parentElement;
        if (!parent) continue;
        const tag = parent.tagName;
        if (["SCRIPT", "STYLE", "NOSCRIPT", "TEXTAREA", "CODE", "PRE"].includes(tag)) continue;
        if (parent.classList.contains("material-symbols-outlined")) continue;
        if (parent.closest("[data-nn-no-translate='1']")) continue;
        if (!ORIGINALS.has(node)) ORIGINALS.set(node, node.nodeValue || "");
        const base = ORIGINALS.get(node) || "";
        const nextVal = lang === "en" ? base : translateTextString(base, lang);
        if (node.nodeValue !== nextVal) node.nodeValue = nextVal;
      }
      qsa("input[placeholder], textarea[placeholder], [aria-label], [title]").forEach((el) => {
        if (!ATTR_ORIGINALS.has(el)) {
          ATTR_ORIGINALS.set(el, {
            ph: el.getAttribute("placeholder"),
            aria: el.getAttribute("aria-label"),
            title: el.getAttribute("title"),
          });
        }
        const saved = ATTR_ORIGINALS.get(el);
        if (saved.ph != null) el.setAttribute("placeholder", lang === "en" ? saved.ph : translateTextString(saved.ph, lang));
        if (saved.aria != null) el.setAttribute("aria-label", lang === "en" ? saved.aria : translateTextString(saved.aria, lang));
        if (saved.title != null) el.setAttribute("title", lang === "en" ? saved.title : translateTextString(saved.title, lang));
      });
    } finally {
      _translating = false;
    }
  }

  function applyLang(lang) {
    const t = normalizeLangCode(lang);
    localStorage.setItem(STORAGE_LANG, t);
    document.documentElement.lang = t === "hg" ? "hi-Latn" : t;
    translateAllDom(t);
    document.title = t === "en" ? BASE_TITLE : translateTextString(BASE_TITLE, t);
    qsa(".lang-btn, .voice-lang-btn, [data-lang]").forEach((b) => {
      const code = normalizeLangCode(b.dataset.lang || b.id?.replace("lang-", "") || "");
      const active = code === t;
      b.classList.toggle("bg-surface-card", active);
      b.classList.toggle("text-on-surface", active);
      b.classList.toggle("shadow-sm", active);
      b.classList.toggle("text-on-surface-variant", !active);
    });
    qsa("[data-nn-lang]").forEach((b) => {
      b.className = b.dataset.nnLang === t
        ? "px-2.5 py-1 rounded-full bg-primary text-on-primary font-label text-label-sm shadow-sm"
        : "px-2.5 py-1 rounded-full text-on-surface-variant font-label text-label-sm";
    });
    qsa("[data-nn-dd-lang]").forEach((b) => {
      const active = normalizeLangCode(b.dataset.nnDdLang || "") === t;
      b.className = active
        ? "px-2.5 py-1.5 rounded-lg bg-primary text-on-primary font-label text-label-sm shadow-sm"
        : "px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface hover:border-primary font-label text-label-sm";
    });
    const profLang = document.getElementById("nn-edit-lang");
    if (profLang && !document.getElementById("nn-profile-edit-modal")?.classList.contains("flex")) {
      profLang.value = t;
    }
    try {
      document.dispatchEvent(new CustomEvent("nn-lang-changed", { detail: { lang: t } }));
    } catch {}
  }

  function applyTheme(theme) {
    const normalized = theme === "emerald" ? "emerald-night" : theme;
    const valid = ["river", "saffron", "midnight", "emerald-night"].includes(normalized) ? normalized : "river";
    localStorage.setItem(STORAGE_THEME, valid);
    if (valid === "river") delete document.documentElement.dataset.nnTheme;
    else document.documentElement.dataset.nnTheme = valid;
    document.documentElement.classList.toggle("dark", valid === "midnight" || valid === "emerald-night");
    const sel = document.getElementById("nn-theme-select");
    if (sel) sel.value = valid;
    qsa("[data-nn-dd-theme]").forEach((b) => {
      const active = b.dataset.nnDdTheme === valid;
      b.classList.toggle("ring-2", active);
      b.classList.toggle("ring-primary", active);
      b.classList.toggle("border-primary", active);
      b.classList.toggle("bg-primary-container", active);
    });
  }

  let _cachedVoices = [];
  function refreshSpeechVoices() {
    if (!window.speechSynthesis?.getVoices) return [];
    const list = window.speechSynthesis.getVoices() || [];
    if (list.length) _cachedVoices = list;
    return _cachedVoices;
  }
  if (window.speechSynthesis) {
    refreshSpeechVoices();
    try {
      window.speechSynthesis.addEventListener("voiceschanged", refreshSpeechVoices);
    } catch {
      window.speechSynthesis.onvoiceschanged = refreshSpeechVoices;
    }
  }

  function pickSpeechVoice(lang) {
    const norm = normalizeLangCode(lang);
    const voices = refreshSpeechVoices();
    const byExact = (code) => voices.find((v) => (v.lang || "").toLowerCase() === code.toLowerCase());
    const byPrefix = (pref) => voices.find((v) => (v.lang || "").toLowerCase().startsWith(pref.toLowerCase()));
    if (norm === "mr") {
      // Fallback Marathi -> Hindi voice when OS lacks mr-IN so Devanagari reads clearly
      return { lang: "mr-IN", voice: byExact("mr-IN") || byPrefix("mr") || byExact("hi-IN") || byPrefix("hi") || byExact("en-IN") || null };
    }
    if (norm === "hi") {
      return { lang: "hi-IN", voice: byExact("hi-IN") || byPrefix("hi") || byExact("mr-IN") || byExact("en-IN") || null };
    }
    if (norm === "hg") {
      return { lang: "en-IN", voice: byExact("en-IN") || byPrefix("hi-IN") || byPrefix("en-GB") || byPrefix("en") || null };
    }
    if (norm === "mg") {
      return { lang: "en-IN", voice: byExact("en-IN") || byExact("mr-IN") || byPrefix("mr") || byExact("hi-IN") || byPrefix("en") || null };
    }
    return { lang: "en-IN", voice: byExact("en-IN") || byPrefix("en-GB") || byPrefix("en-US") || byPrefix("en") || null };
  }

  function speakText(text, lang, onFinish) {
    if (!window.speechSynthesis) {
      toast("Speech output unavailable in this browser.", "warn");
      if (onFinish) onFinish();
      return;
    }
    const clean = String(text || "").trim();
    if (!clean) {
      if (onFinish) onFinish();
      return;
    }
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(clean.slice(0, 1400));
    const { lang: bcp, voice } = pickSpeechVoice(lang);
    u.lang = voice?.lang || bcp;
    if (voice) u.voice = voice;
    u.rate = 0.96;
    let keepAlive = null;
    const done = () => {
      if (keepAlive) { clearInterval(keepAlive); keepAlive = null; }
      if (onFinish) onFinish();
    };
    u.onend = done;
    u.onerror = done;
    // Prevent Chromium 15-second SpeechSynthesis stall on longer texts
    keepAlive = setInterval(() => {
      if (!window.speechSynthesis.speaking) { clearInterval(keepAlive); keepAlive = null; return; }
      window.speechSynthesis.resume();
    }, 10000);
    window.speechSynthesis.speak(u);
  }

  function initMotionCanvas() {
    // Moving particle background intentionally removed for a clean, calm, static aesthetic
    const existing = document.getElementById("nn-motion-layer");
    if (existing) existing.remove();
  }

  function initThemeAndA11yDock() {
    initMotionCanvas();
    applyTheme(localStorage.getItem(STORAGE_THEME) || "river");
    const dock = document.getElementById("nn-a11y-dock") || document.getElementById("nn-senior-quick")?.parentElement;
    if (dock) {
      dock.id = "nn-a11y-dock";
      dock.className = "w-full max-w-full mx-auto px-3 sm:px-5 lg:px-8 pt-2 pb-1 flex flex-wrap items-center justify-end gap-1.5 relative z-20";
      const mainEl = qs("main");
      const hasSidebar = Boolean(document.getElementById("officer-sidebar") || document.getElementById("worker-sidebar") || qs("aside"));
      if (mainEl) {
        if (document.body.className.includes("lg:grid-cols-12")) {
          dock.classList.add("lg:col-span-12");
          if (dock.parentElement !== document.body || dock !== document.body.firstElementChild) document.body.prepend(dock);
        } else if (hasSidebar && (document.body.classList.contains("lg:flex-row") || document.body.className.includes("flex-row"))) {
          if (dock.parentElement !== mainEl) mainEl.prepend(dock);
        } else if (mainEl.parentElement && dock.nextElementSibling !== mainEl) {
          mainEl.parentElement.insertBefore(dock, mainEl);
        }
      }
    }
    if (dock && !document.getElementById("nn-theme-select")) {
      const sel = document.createElement("select");
      sel.id = "nn-theme-select";
      sel.setAttribute("aria-label", "Visual Theme");
      sel.className = "px-3 py-1.5 rounded-full font-label text-label-sm bg-surface-card text-on-surface border border-outline-strong shadow-sm cursor-pointer";
      sel.innerHTML = `
        <option value="river">Light · River Daylight</option>
        <option value="saffron">Light · Saffron Sunrise</option>
        <option value="midnight">Dark · Midnight Indigo</option>
        <option value="emerald-night">Dark · Emerald Aurora</option>`;
      sel.value = localStorage.getItem(STORAGE_THEME) || "river";
      if (sel.value === "emerald") sel.value = "emerald-night";
      sel.addEventListener("change", () => applyTheme(sel.value));
      dock.prepend(sel);
    }

    const setSenior = (on) => {
      document.body.classList.toggle("nn-senior-mode", on);
      localStorage.setItem(STORAGE_SENIOR, on ? "1" : "0");
    };
    if (localStorage.getItem(STORAGE_SENIOR) === "1") setSenior(true);
    document.getElementById("nn-senior-quick")?.addEventListener("click", () => setSenior(!document.body.classList.contains("nn-senior-mode")));

    const readBtn = document.getElementById("nn-read-aloud");
    let readingNow = false;
    readBtn?.addEventListener("click", () => {
      if (!window.speechSynthesis) return toast("Speech synthesis unavailable in this browser.", "warn");
      if (readingNow) {
        window.speechSynthesis.cancel();
        readingNow = false;
        const lbl = qs("span:last-child", readBtn);
        if (lbl) lbl.textContent = translateTextString("Read Aloud", getLang());
        return;
      }
      const l = getLang();
      const parts = qsa("main h1, main h2, main p, main article h2, main [id*='kpi']").slice(0, 12).map((el) => (el.textContent || "").trim()).filter(Boolean);
      const textToSpeak = parts.join(". ") || `${qs("main h1")?.textContent || document.title}. ${qs("main p")?.textContent || ""}`;
      readingNow = true;
      const lbl = qs("span:last-child", readBtn);
      if (lbl) lbl.textContent = translateTextString("Stop Reading", l);
      speakText(textToSpeak, l, () => {
        readingNow = false;
        const endLbl = qs("span:last-child", readBtn);
        if (endLbl) endLbl.textContent = translateTextString("Read Aloud", getLang());
      });
    });

    qsa('[id^="lang-"], .lang-btn, .voice-lang-btn, [data-lang]').forEach((b) => {
      const txt = (b.textContent || "").trim().toLowerCase();
      const raw = b.dataset.lang || (b.id?.startsWith("lang-") ? b.id.slice(5) : "") || (txt === "मराठी" ? "mr" : txt === "हिंदी" ? "hi" : txt === "hinglish" ? "hg" : txt === "minglish" ? "mg" : txt === "english" ? "en" : "");
      if (raw) b.addEventListener("click", () => applyLang(raw));
    });

    // When a page lacks inline language buttons, place switcher cleanly inside bottom dock (zero header overlap)
    if (!qsa("[data-lang], .lang-btn, .voice-lang-btn").length && dock && !document.getElementById("nn-dock-langs")) {
      const pill = document.createElement("div");
      pill.id = "nn-dock-langs";
      pill.dataset.nnNoTranslate = "1";
      pill.className = "inline-flex flex-wrap max-w-full items-center gap-1 p-1 rounded-full bg-surface-card text-on-surface border border-outline-strong shadow-md";
      pill.innerHTML = `<button type="button" data-nn-lang="mr">मराठी</button><button type="button" data-nn-lang="hi">हिंदी</button><button type="button" data-nn-lang="hg">Hinglish</button><button type="button" data-nn-lang="mg">Minglish</button><button type="button" data-nn-lang="en">EN</button>`;
      dock.prepend(pill);
      qsa("[data-nn-lang]", pill).forEach((b) => b.addEventListener("click", () => applyLang(b.dataset.nnLang)));
    }

    let rafQueued = false;
    const obs = new MutationObserver(() => {
      const cur = getLang();
      if (cur === "en" || _translating || rafQueued) return;
      rafQueued = true;
      requestAnimationFrame(() => {
        rafQueued = false;
        const active = getLang();
        if (active !== "en" && !_translating) translateAllDom(active);
      });
    });
    obs.observe(document.body, { childList: true, subtree: true, characterData: true });
    applyLang(getLang());
  }

  function toast(msg, tone = "info") {
    let box = document.getElementById("nn-live-toast");
    if (!box) {
      box = Object.assign(document.createElement("div"), { id: "nn-live-toast" });
      box.setAttribute("role", "status");
      document.body.appendChild(box);
    }
    const styles = {
      info: "bg-surface-card border-primary text-on-surface",
      success: "bg-success-container border-success text-on-success-container",
      warn: "bg-warning-container border-warning text-on-warning-container",
      error: "bg-urgent-container border-urgent text-on-urgent-container"
    };
    const icon = tone === "success" ? "check_circle" : tone === "error" ? "error" : tone === "warn" ? "warning" : "info";
    box.className = `fixed top-4 left-1/2 -translate-x-1/2 z-[80] max-w-md w-[calc(100vw-2rem)] px-4 py-3 rounded-xl shadow-lg border font-label text-label-lg flex items-center gap-2.5 ${styles[tone] || styles.info}`;
    box.innerHTML = `<span class="material-symbols-outlined text-[20px]">${icon}</span><span class="flex-1">${esc(translateTextString(msg, getLang()))}</span>`;
    box.style.opacity = "1";
    clearTimeout(box._t);
    box._t = setTimeout(() => { box.style.opacity = "0"; }, 4200);
  }

  async function api(url, opts = {}) {
    const headers = new Headers(opts.headers || {});
    if (!(opts.body instanceof FormData) && opts.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    const resp = await fetch(url, { credentials: "same-origin", ...opts, headers });
    const text = await resp.text();
    let data = {};
    try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text }; }
    if (!resp.ok) {
      // Session missing/expired on a protected page -> send user to the right sign-in screen
      if (resp.status === 401 && !/login|auth/.test(PAGE)) {
        const dest = PAGE.startsWith("officer_") ? "/officer/login" : PAGE.startsWith("field_") ? "/field/login" : PAGE === "citizen_grievances" ? "/citizen/auth" : "";
        if (dest) { location.href = dest; return new Promise(() => {}); }
      }
      const d = data.detail;
      const msg = typeof d === "string" ? d
        : Array.isArray(d) ? d.map((x) => `${(x.loc || []).slice(-1)[0] || "field"}: ${x.msg}`).join("; ")
        : resp.status === 429 ? "Too many requests. Please wait a moment and retry."
        : resp.status >= 500 ? "Server is busy. Please retry in a few seconds."
        : `HTTP ${resp.status}`;
      throw new Error(msg);
    }
    return data;
  }

  function pillClass(s) {
    const v = String(s || "").toLowerCase();
    if (v === "closed" || v === "resolved" || v === "work_completed" || v === "verified") return "bg-success-container text-on-success-container";
    if (v === "disputed" || v === "escalated" || v === "policy held") return "bg-urgent-container text-on-urgent-container";
    if (v === "in progress" || v === "accepted" || v === "en_route" || v === "on_site") return "bg-primary-container text-on-primary-container";
    return "bg-warning-container text-on-warning-container";
  }

  function workStatusLabel(ws) {
    const v = String(ws || "ASSIGNED").toUpperCase();
    if (v === "EN_ROUTE") return "En Route";
    if (v === "ON_SITE") return "On Site";
    if (v === "WORK_COMPLETED") return "Work Completed";
    if (v === "ACCEPTED") return "Accepted";
    if (v === "VERIFIED") return "Verified";
    return "Assigned";
  }

  function priorityClass(p) {
    const v = String(p || "").toUpperCase();
    if (v === "CRITICAL" || v === "URGENT" || v === "HIGH") return "bg-urgent-container text-on-urgent-container";
    return "bg-primary-container text-on-primary-container";
  }

  function propagateTicketLinks(gid) {
    if (!gid) return;
    const e = encodeURIComponent(gid);
    qsa("a[href]").forEach((a) => {
      const h = a.getAttribute("href");
      if (h === "/track") a.href = `/track/${e}`;
      else if (h === "/track/dispute") a.href = `/track/${e}/dispute`;
      else if (h === "/track/rate") a.href = `/track/${e}/rate`;
      else if (h === "/officer/cases") a.href = `/officer/cases/${e}`;
      else if (h === "/officer/unmask") a.href = `/officer/cases/${e}/unmask`;
      else if (h === "/officer/work-orders") a.href = `/officer/cases/${e}/work-order`;
      else if (h === "/field/order") a.href = `/field/orders/${e}`;
    });
  }

  function normalizeTicketInput(raw) {
    let v = String(raw || "").trim().replace(/^#+/, "").replace(/[\s_]+/g, "-").toUpperCase();
    if (/^\d{1,8}$/.test(v)) v = `GRV-${v.padStart(5, "0")}`;
    else {
      const m = v.match(/^GRV-(\d{1,8})$/);
      if (m) v = `GRV-${m[1].padStart(5, "0")}`;
    }
    return v;
  }

  function activeGrievanceId(allowStorageFallback = true) {
    const params = new URLSearchParams(location.search);
    const rawQ = params.get("id") || params.get("gid") || params.get("ticket") || params.get("ticket_id") || (location.hash ? location.hash.slice(1) : "");
    const q = normalizeTicketInput(rawQ);
    const ctxId = normalizeTicketInput(CTX.grievance_id || "");
    const fallback = allowStorageFallback ? normalizeTicketInput(localStorage.getItem(STORAGE_ACTIVE_GID) || "") : "";
    const gid = (ctxId || q || fallback).trim().toUpperCase();
    if (gid) localStorage.setItem(STORAGE_ACTIVE_GID, gid);
    return gid;
  }

  function connectWorkOrderStream(onAnyUpdate) {
    if (!window.EventSource) return null;
    try {
      if (window._nnWorkOrderStream) {
        try { window._nnWorkOrderStream.close(); } catch {}
      }
      const es = new EventSource("/api/v1/work-orders/stream");
      window._nnWorkOrderStream = es;
      let debounceTimer = null;
      let lastType = "";
      let lastPayload = {};
      const connectedAt = Date.now();
      const refreshHandler = (ev) => {
        let payload = {};
        try { payload = JSON.parse(ev.data || "{}"); } catch {}
        // Skip burst replay of historical events emitted immediately on stream connect
        if (Date.now() - connectedAt < 1200) return;
        lastType = ev.type;
        lastPayload = payload;
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
          if (onAnyUpdate) onAnyUpdate(lastType, lastPayload);
        }, 300);
      };
      ["work_order_dispatched", "work_order_updated", "status_updated", "cluster_dispatched", "sla_escalated", "after_photo_uploaded"].forEach((t) => {
        es.addEventListener(t, refreshHandler);
      });
      window.addEventListener("pagehide", () => { try { es.close(); } catch {} }, { once: true });
      return es;
    } catch {
      return null;
    }
  }

  async function captureVoice(langCode, { onStatus, onText, onStart, onEnd }) {
    const norm = normalizeLangCode(langCode);
    const speechLang = norm === "mr" ? "mr-IN" : norm === "mg" ? "mr-IN" : norm === "hi" ? "hi-IN" : norm === "hg" ? "en-IN" : "en-IN";
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

    // Primary: Live streaming Web Speech API (instant real-time recognition in mr-IN, hi-IN, en-IN)
    if (SR) {
      const sr = new SR();
      sr.lang = speechLang;
      sr.continuous = true;
      sr.interimResults = true;
      sr.maxAlternatives = 1;
      let finalTranscript = "";
      let active = true;
      if (onStart) onStart();
      if (onStatus) onStatus(`Listening live (${speechLang})... Speak now`);

      sr.onresult = (e) => {
        let interim = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const seg = e.results[i][0]?.transcript || "";
          if (e.results[i].isFinal) finalTranscript += (finalTranscript ? " " : "") + seg.trim();
          else interim += seg;
        }
        const combined = `${finalTranscript}${interim ? (finalTranscript ? " " : "") + interim.trim() : ""}`.trim();
        if (combined && onText) onText(combined, !interim);
        if (onStatus && combined) onStatus(`Captured (${speechLang}): live transcription active`);
      };

      sr.onerror = (ev) => {
        if (ev?.error === "not-allowed" || ev?.error === "service-not-allowed") {
          toast("Microphone permission blocked. Please allow mic access or type below.", "warn");
        } else if (ev?.error === "no-speech") {
          if (onStatus) onStatus("No speech heard — tap Start Recording and speak clearly.");
        }
      };

      sr.onend = () => {
        active = false;
        if (onEnd) onEnd(finalTranscript.trim());
      };

      try {
        sr.start();
        return {
          stopNow: () => {
            if (active) {
              try { sr.stop(); } catch {}
            }
          },
          finished: Promise.resolve()
        };
      } catch {}
    }

    // Fallback: Record audio blob via MediaRecorder and transcribe via backend Whisper / Gemini endpoint
    if (navigator.mediaDevices?.getUserMedia && window.MediaRecorder) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (onStart) onStart();
        if (onStatus) onStatus(`Recording (${speechLang})... Tap Stop when done`);
        const rec = new MediaRecorder(stream);
        const chunks = [];
        rec.ondataavailable = (e) => e.data?.size && chunks.push(e.data);
        const stopPromise = new Promise((res) => {
          rec.onstop = () => {
            stream.getTracks().forEach((t) => t.stop());
            res(new Blob(chunks, { type: rec.mimeType || "audio/webm" }));
          };
        });
        rec.start();
        const timer = setTimeout(() => rec.state !== "inactive" && rec.stop(), 10000);
        return {
          stopNow: () => { clearTimeout(timer); if (rec.state !== "inactive") rec.stop(); },
          finished: (async () => {
            const blob = await stopPromise;
            if (onStatus) onStatus("Transcribing audio...");
            const fd = new FormData();
            fd.append("audio", blob, "voice.webm");
            fd.append("language", norm || "mr");
            const resp = await api("/api/v1/intake/transcribe", { method: "POST", body: fd });
            const out = (resp.transcript || resp.text || "").trim();
            if (out && onText) onText(out, true);
            if (onStatus) onStatus(out ? `Captured (${speechLang})` : "Speech could not be decoded — please edit or type text below.");
            if (onEnd) onEnd(out);
          })()
        };
      } catch {
        toast("Microphone access unavailable or denied. Please type your grievance below.", "warn");
      }
    } else {
      toast("Speech capture requires Chrome/Edge microphone permission or typing below.", "info");
    }
    if (onEnd) onEnd("");
    return null;
  }

  function hydrateOfficerSidebar(loginRedirect = "/officer/login") {
    const off = CTX.officer;
    const sb = document.getElementById("officer-sidebar") || document.getElementById("worker-sidebar") || qs("aside");
    if (!sb) return;
    const hasInlineMenu = Array.from(document.querySelectorAll("script:not([src])")).some((s) => (s.textContent || "").includes("worker-menu-btn") || (s.textContent || "").includes("officer-menu-btn"));
    if (!hasInlineMenu) {
      const mBtn = document.getElementById("worker-menu-btn") || document.getElementById("officer-menu-btn");
      if (mBtn && !mBtn.dataset.nnMenuBound) {
        mBtn.dataset.nnMenuBound = "1";
        mBtn.addEventListener("click", () => { sb.classList.toggle("hidden"); sb.classList.toggle("flex"); });
      }
    }
    if (off) {
      const card = qs(".p-3.rounded-md.bg-surface.border, .p-3.rounded-xl.bg-surface.border", sb);
      if (card) card.innerHTML = `<span class="font-label text-label-lg">${esc(off.full_name)}</span><span class="px-2 py-0.5 self-start rounded-full bg-primary-container text-on-primary-container font-mono text-label-sm">${esc(off.department_id)} • ${esc(off.role)}</span>`;
      const fn = document.getElementById("fw-worker-name"); if (fn) fn.textContent = off.full_name || "Field Crew";
      const fm = document.getElementById("fw-worker-meta"); if (fm) fm.textContent = `${off.user_id || ""} • ${off.department_id || ""}`;
    }
    qsa("a, button", sb).forEach((el) => {
      if (el.dataset && el.dataset.nnLogout === "1") return;
      const href = (el.getAttribute("href") || "").toLowerCase();
      const txt = (el.textContent || "").trim().toLowerCase();
      if (
        txt === "sign out" ||
        txt === "citizen view" ||
        txt === "field worker sync" ||
        txt === "officer sync view" ||
        href.includes("12_worker_login") ||
        href.includes("04_officer_login") ||
        href.includes("01_landing.html")
      ) {
        el.remove();
      }
    });
    let foot = qsa("div.pt-4.border-t", sb).pop();
    if (!foot) {
      foot = Object.assign(document.createElement("div"), { className: "flex flex-col gap-2 pt-4 border-t border-outline" });
      sb.appendChild(foot);
    }
    if (foot && !qs('[data-nn-logout="1"]', sb)) {
      const btn = Object.assign(document.createElement("button"), { type: "button", className: "flex items-center gap-2 px-3 py-2 rounded-md text-label-lg text-on-urgent-container hover:bg-urgent-container/60 w-full text-left" });
      btn.dataset.nnLogout = "1";
      btn.innerHTML = '<span class="material-symbols-outlined text-[18px]">logout</span><span>Sign Out</span>';
      btn.addEventListener("click", async () => { try { await api("/api/v1/auth/logout", { method: "POST" }); } catch {} location.href = loginRedirect; });
      foot.appendChild(btn);
    }
  }

  // --- Page Controllers ---

  function sanitizeNextPath(raw) {
    if (!raw) return "";
    const s = String(raw).trim();
    if (!s.startsWith("/") || s.startsWith("//") || s.includes("://") || s.includes("\\")) return "";
    return /^\/(submit|submit\/voice|track|home|citizen\/grievances|transparency|profile)(\/[A-Za-z0-9._\-]+)*(\?[A-Za-z0-9._=&%-]*)?(#[A-Za-z0-9._\-]*)?$/.test(s) ? s : "";
  }

  function initIntro() {
    const FALLBACK_TARGETS = {
      "intro-card-add-grievance": "/submit",
      "intro-card-track-grievance": "/track",
      "intro-card-citizen-portal": "/home",
    };

    const extractCardTarget = (card) => {
      if (!card) return "/home";
      const fromData = sanitizeNextPath(card.dataset?.target);
      if (fromData) return fromData;
      const rawHref = card.getAttribute("href") || "";
      const direct = sanitizeNextPath(rawHref);
      if (direct) return direct;
      if (rawHref.startsWith("/citizen/auth?")) {
        try {
          const parsed = new URL(rawHref, location.origin);
          const next = sanitizeNextPath(parsed.searchParams.get("next"));
          if (next) return next;
        } catch {}
      }
      return FALLBACK_TARGETS[card.id] || "/home";
    };

    const fetchCitizenSession = () =>
      fetch("/api/v1/citizen/me", { credentials: "same-origin", cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((data) => data?.citizen || (data?.citizen_id ? data : null))
        .catch(() => null);

    const syncIntroCards = (isSignedIn) => {
      Object.keys(FALLBACK_TARGETS).forEach((id) => {
        const card = document.getElementById(id);
        if (!card) return;
        const target = extractCardTarget(card);
        card.setAttribute("data-target", target);
        card.setAttribute(
          "href",
          isSignedIn ? target : `/citizen/auth?next=${encodeURIComponent(target)}`
        );
      });
    };

    const renderIntroSessionBar = (citizen) => {
      const existing = document.getElementById("intro-citizen-status");
      if (!citizen) {
        if (existing) existing.remove();
        return;
      }
      const topSlot = document.getElementById("intro-top-session");
      const targetParent = topSlot || document.querySelector("header");
      if (!targetParent) return;
      const bar = existing || document.createElement("a");
      bar.id = "intro-citizen-status";
      bar.href = "/profile";
      bar.className = "inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-primary-container text-on-primary-container border border-primary/35 text-label-sm font-label shadow-sm shrink-0 hover:border-primary";
      const firstName = String(citizen.full_name || "Citizen").trim().split(/\s+/)[0] || "Citizen";
      bar.innerHTML = `<span class="material-symbols-outlined text-[15px]" aria-hidden="true">verified_user</span><span data-nn-no-translate="1">${esc(firstName)}</span>`;
      if (!existing || existing.parentElement !== targetParent) {
        targetParent.appendChild(bar);
      }
    };

    const clearPending = () => {
      try { sessionStorage.removeItem(STORAGE_PENDING_NEXT); } catch {}
    };
    document.getElementById("intro-signin-btn")?.addEventListener("click", clearPending);
    document.getElementById("intro-register-btn")?.addEventListener("click", clearPending);

    let sessionPromise = fetchCitizenSession().then((cit) => {
      syncIntroCards(Boolean(cit));
      renderIntroSessionBar(cit);
      return cit;
    });

    window.addEventListener("pageshow", () => {
      sessionPromise = fetchCitizenSession().then((cit) => {
        syncIntroCards(Boolean(cit));
        renderIntroSessionBar(cit);
        return cit;
      });
    });

    Object.keys(FALLBACK_TARGETS).forEach((id) => {
      const card = document.getElementById(id);
      if (!card) return;
      card.addEventListener("click", async (e) => {
        e.preventDefault();
        const target = extractCardTarget(card);
        const citizen = await sessionPromise;
        if (citizen) {
          clearPending();
          location.href = target;
        } else {
          try { sessionStorage.setItem(STORAGE_PENDING_NEXT, target); } catch {}
          location.href = `/citizen/auth?next=${encodeURIComponent(target)}`;
        }
      });
    });
  }

  async function initHome() {
    // Auth-gate "My Grievances" so it appears cleanly after sign-in/registration and stays in sync on BFCache/pageshow
    const authOnlyEls = qsa('[data-auth-only="citizen"]');
    const authBtn = document.getElementById("home-auth-btn");
    const authBtnMob = document.getElementById("home-auth-btn-mobile");
    const syncHomeSession = () =>
      fetch("/api/v1/citizen/me", { credentials: "same-origin", cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((data) => {
          const cit = data?.citizen || (data?.citizen_id ? data : null);
          if (cit) {
            authOnlyEls.forEach((el) => {
              el.hidden = false;
              el.classList.remove("hidden");
              if (el.id === "home-my-grievances-nav") {
                el.classList.add("inline-flex");
              }
            });
            const firstName = String(cit.full_name || "Citizen").trim().split(/\s+/)[0] || "Account";
            if (authBtn) {
              authBtn.textContent = firstName;
              authBtn.href = "/profile";
              authBtn.setAttribute("data-nn-no-translate", "1");
            }
            if (authBtnMob) {
              authBtnMob.textContent = firstName;
              authBtnMob.href = "/profile";
              authBtnMob.setAttribute("data-nn-no-translate", "1");
            }
            if (getLang() !== "en") translateAllDom(getLang());
          } else {
            authOnlyEls.forEach((el) => {
              el.hidden = true;
              el.classList.add("hidden");
              el.classList.remove("inline-flex");
            });
            if (authBtn) {
              authBtn.removeAttribute("data-nn-no-translate");
              authBtn.href = "/citizen/auth";
              authBtn.textContent = translateTextString("Sign In / Register", getLang());
            }
            if (authBtnMob) {
              authBtnMob.removeAttribute("data-nn-no-translate");
              authBtnMob.href = "/citizen/auth";
              authBtnMob.textContent = translateTextString("Citizen Sign In / Register", getLang());
            }
          }
        })
        .catch(() => {
          authOnlyEls.forEach((el) => el.classList.add("hidden"));
        });
    syncHomeSession();
    window.addEventListener("pageshow", syncHomeSession);

    let liveTalukas = {};
    try {
      const [stats, deptsData] = await Promise.all([
        api("/api/v1/public/stats"),
        api("/api/departments").catch(() => ({ items: [] })),
      ]);
      const setTxt = (id, val) => { const el = document.getElementById(id); if (el && val != null) el.textContent = String(val); };
      const liveTotal = Number(stats.live_total_count ?? stats.live_submissions_count ?? 0);
      const liveResolved = Number(stats.live_resolved_count ?? 0);
      const liveOpen = Number(stats.live_open_count ?? 0);
      const liveProt = Number(stats.live_sensitive_protected_count ?? 0);
      liveTalukas = stats.live_taluka_breakdown || {};
      setTxt("kpi-depts", stats.total_departments);
      setTxt("kpi-depts-sub", `D001 – D${String(stats.total_departments || 20).padStart(3, "0")} Connected`);
      setTxt("kpi-resolved", liveResolved);
      setTxt("kpi-resolved-sub", `of ${liveTotal} live cases`);
      setTxt("kpi-open", liveOpen);
      setTxt("kpi-open-sub", `Avg SLA: ${stats.avg_sla_days} days`);
      setTxt("kpi-protected", liveProt);

      const vp = document.getElementById("nn-dept-marquee-viewport");
      const track = document.getElementById("nn-dept-marquee-track");
      const depts = Array.isArray(deptsData?.items) ? deptsData.items : [];
      if (track && depts.length) {
        const buildCard = (d, isClone = false) => {
          const imgSrc = d.banner_url || `/static/img/departments/${encodeURIComponent(d.department_id)}.webp`;
          return `<a href="/submit?dept=${encodeURIComponent(d.department_id)}" class="nn-dept-glass-card" ${isClone ? 'aria-hidden="true" tabindex="-1"' : ""}>
            <div class="nn-dept-card-banner">
              <img src="${esc(imgSrc)}" alt="${esc(d.department_name)}" loading="lazy" decoding="async">
              <span class="nn-dept-code-pill font-mono" data-nn-no-translate="1">${esc(d.department_id)}</span>
            </div>
            <div class="p-4 flex flex-col justify-between gap-3 flex-1 relative z-10">
              <div class="flex flex-col gap-1">
                <h3 class="font-title text-title-md text-on-surface leading-snug line-clamp-2">${esc(d.department_name)}</h3>
                <p class="text-label-sm text-on-surface-variant line-clamp-2">${esc(d.service_scope || "District civic service & redressal")}</p>
              </div>
              <span class="nn-dept-cta-btn">
                <span>File in Department</span>
                <span class="material-symbols-outlined text-[16px]" aria-hidden="true">arrow_forward</span>
              </span>
            </div>
          </a>`;
        };
        // Duplicate card sequence once so -50% CSS translate creates a seamless infinite round scroll
        track.innerHTML = depts.map((d) => buildCard(d, false)).join("") + depts.map((d) => buildCard(d, true)).join("");

        const pauseBtn = document.getElementById("dept-scroll-pause");
        const prevBtn = document.getElementById("dept-scroll-prev");
        const nextBtn = document.getElementById("dept-scroll-next");
        if (pauseBtn && vp && !pauseBtn.dataset.nnBound) {
          pauseBtn.dataset.nnBound = "1";
          pauseBtn.addEventListener("click", () => {
            const paused = vp.classList.toggle("nn-marquee-paused");
            pauseBtn.innerHTML = paused
              ? `<span class="material-symbols-outlined text-[16px]" aria-hidden="true">play_arrow</span><span>${esc(translateTextString("Resume", getLang()))}</span>`
              : `<span class="material-symbols-outlined text-[16px]" aria-hidden="true">pause</span><span>${esc(translateTextString("Pause", getLang()))}</span>`;
          });
        }
        const nudge = (delta) => {
          if (!vp) return;
          vp.classList.add("nn-manual-scroll");
          vp.scrollBy({ left: delta, behavior: "smooth" });
        };
        prevBtn?.addEventListener("click", () => nudge(-300));
        nextBtn?.addEventListener("click", () => nudge(300));
        if (getLang() !== "en") translateAllDom(getLang());
      }
    } catch {}
    const mapHost = document.getElementById("nn-home-nanded-map");
    if (mapHost && window.NewNivaranMap?.renderInteractiveMap) {
      window.NewNivaranMap.renderInteractiveMap(mapHost, {
        selectedTaluka: "Nanded",
        talukaStats: liveTalukas,
        showActionButton: true,
        title: "Nanded District Interactive Map (16 Talukas & City)"
      });
    }
    const form = qs("main form, form");
    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const gid = normalizeTicketInput(qs("input", form)?.value || "");
        if (!gid) return toast("Please enter a valid Ticket ID.", "warn");
        localStorage.setItem(STORAGE_ACTIVE_GID, gid);
        location.href = `/track/${encodeURIComponent(gid)}`;
      });
    }
  }

  function initCitizenAuth() {
    let storedNext = "";
    try { storedNext = sessionStorage.getItem(STORAGE_PENDING_NEXT) || ""; } catch {}
    const authQs = new URLSearchParams(location.search);
    const nextTarget =
      sanitizeNextPath(authQs.get("next")) ||
      sanitizeNextPath(storedNext);
    if (authQs.get("mode") === "register" || authQs.get("tab") === "register") {
      document.getElementById("mode-register")?.click();
    }
    // Require sign-in or registration from any intro entry point (no guest bypass link)
    qsa('main section:first-child a[href="/submit"]').forEach((a) => {
      a.classList.add("hidden");
    });

    if (nextTarget) {
      const destLabels = {
        "/submit": "New Grievance",
        "/submit/voice": "Voice Grievance",
        "/track": "Track & Confirm",
        "/home": "Citizen Portal",
        "/citizen/grievances": "My Grievances",
        "/transparency": "Public Transparency",
      };
      const destLabel = destLabels[nextTarget] || nextTarget;

      // If citizen is already signed in, jump straight to the requested card target
      fetch("/api/v1/citizen/me", { credentials: "same-origin", cache: "no-store" })
        .then((r) => {
          if (r.ok) {
            try { sessionStorage.removeItem(STORAGE_PENDING_NEXT); } catch {}
            location.replace(nextTarget);
          }
        })
        .catch(() => {});

      const panelSignin = document.getElementById("panel-signin");
      if (panelSignin && panelSignin.parentElement && !document.getElementById("nn-next-redirect-banner")) {
        const banner = document.createElement("div");
        banner.id = "nn-next-redirect-banner";
        banner.className = "rounded-xl border border-primary/40 bg-primary-container/70 px-4 py-3 text-body-md text-on-primary-container flex items-center gap-2";
        banner.innerHTML = `<span class="material-symbols-outlined text-[20px] shrink-0" aria-hidden="true">info</span><span>Sign in or register to open <strong>${esc(destLabel)}</strong>. You will be redirected automatically.</span>`;
        panelSignin.parentElement.insertBefore(banner, panelSignin);
      }

      const signinLbl = qs("#citizen-signin-submit span:last-child");
      if (signinLbl) signinLbl.textContent = `Sign In & Open ${destLabel}`;
      const regLbl = qs("#citizen-reg-submit span:last-child");
      if (regLbl) regLbl.textContent = `Register & Open ${destLabel}`;

      qsa('main section:first-child a[href="/submit"]').forEach((a) => {
        a.classList.add("hidden");
      });

      toast(`Sign in or register to open ${destLabel}.`, "info");
    }

    const validateIndianMobileClient = (raw) => {
      const compact = String(raw || "").trim().replace(/[\s().-]/g, "");
      if (!compact) return { ok: false, msg: "Enter a genuine 10-digit Indian mobile number starting with 6, 7, 8, or 9." };
      if (compact.startsWith("+") && !compact.startsWith("+91")) return { ok: false, msg: "Only Indian (+91) mobile numbers are allowed." };
      if (compact.startsWith("00") && !compact.startsWith("0091")) return { ok: false, msg: "Only Indian (+91) mobile numbers are allowed." };
      const digits = compact.replace(/\D/g, "");
      let cand = "";
      if (digits.length === 10) cand = digits;
      else if (digits.length === 11 && digits.startsWith("0")) cand = digits.slice(1);
      else if (digits.length === 12 && digits.startsWith("91")) cand = digits.slice(2);
      else if (digits.length === 14 && digits.startsWith("0091")) cand = digits.slice(4);
      else return { ok: false, msg: "Enter a genuine 10-digit Indian mobile number starting with 6, 7, 8, or 9." };

      if (!/^[6-9]\d{9}$/.test(cand)) return { ok: false, msg: "Indian mobile numbers must be 10 digits starting with 6, 7, 8, or 9." };
      if (new Set(cand.split("")).size <= 2 || /(\d)\1{5,}/.test(cand)) {
        return { ok: false, msg: "Random, repeated, or non-Indian numbers are not allowed." };
      }
      const dummy = new Set(["9876543210", "6789012345", "7890123456", "8901234567", "9012345678", "9000000001", "9876501234", "6123456789", "7123456789", "8123456789", "9123456789"]);
      if (dummy.has(cand) || cand.slice(0, 5) === cand.slice(5)) {
        return { ok: false, msg: "Random, repeated, or non-Indian numbers are not allowed." };
      }
      return { ok: true, phone: cand };
    };

    const regLangEl = document.getElementById("citizen-reg-lang");
    if (regLangEl) {
      if (localStorage.getItem(STORAGE_LANG)) {
        regLangEl.value = getLang();
      } else {
        applyLang(regLangEl.value || "mr");
      }
      regLangEl.addEventListener("change", () => {
        const chosen = normalizeLangCode(regLangEl.value || "mr");
        localStorage.setItem("nn_user_pref_lang", chosen);
        applyLang(chosen);
      });
    }

    const signIn = async () => {
      try {
        const rawPhone = (document.getElementById("citizen-signin-phone") || qs('#panel-signin input[type="tel"]'))?.value.trim() || "";
        const res = await api("/api/v1/citizen/login", {
          method: "POST",
          body: JSON.stringify({
            phone: rawPhone,
            password: (document.getElementById("citizen-signin-password") || qs('#panel-signin input[type="password"]'))?.value || ""
          })
        });
        try {
          localStorage.removeItem(STORAGE_ACTIVE_GID);
          if (document.getElementById("senior-signin-check")?.checked || res.citizen?.is_senior) {
            localStorage.setItem(STORAGE_SENIOR, "1");
            document.body.classList.add("nn-senior-mode");
          }
          if (res.citizen?.preferred_language) applyLang(res.citizen.preferred_language);
          sessionStorage.removeItem(STORAGE_PENDING_NEXT);
        } catch {}
        location.replace(nextTarget || "/citizen/grievances");
      } catch (err) { toast(err.message, "error"); }
    };
    (document.getElementById("citizen-signin-submit") || qs("#panel-signin button"))?.addEventListener("click", signIn);
    (document.getElementById("citizen-signin-password") || qs('#panel-signin input[type="password"]'))?.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); signIn(); } });

    const regPhoneIn = document.getElementById("citizen-reg-phone") || qs('#panel-register input[type="tel"]');
    const regPhoneHint = document.getElementById("citizen-reg-phone-hint");
    const sendOtpBtn = document.getElementById("citizen-reg-send-otp");
    const otpRow = document.getElementById("citizen-reg-otp-row");
    const otpIn = document.getElementById("citizen-reg-otp");
    const verifyOtpBtn = document.getElementById("citizen-reg-verify-otp");
    const otpStatus = document.getElementById("citizen-reg-otp-status");
    const otpPreview = document.getElementById("citizen-reg-otp-preview");
    const otpTimerEl = document.getElementById("citizen-reg-otp-timer");

    let verifiedPhoneNorm = "";
    let verifiedPhoneToken = "";
    let otpPollTimer = null;
    let otpCooldownTimer = null;
    let otpCooldownUntil = 0;

    const stopOtpPoll = () => {
      if (otpPollTimer) {
        clearInterval(otpPollTimer);
        otpPollTimer = null;
      }
    };

    const stopOtpCooldown = (resetLabel = true) => {
      if (otpCooldownTimer) {
        clearInterval(otpCooldownTimer);
        otpCooldownTimer = null;
      }
      otpCooldownUntil = 0;
      if (otpTimerEl) {
        otpTimerEl.textContent = "";
        otpTimerEl.classList.add("hidden");
      }
      if (sendOtpBtn && resetLabel) {
        sendOtpBtn.disabled = false;
        sendOtpBtn.textContent = translateTextString("Send OTP", getLang());
      }
    };

    const startOtpCooldown = (seconds = 60, phoneKey = "") => {
      const waitSec = Math.max(1, Number(seconds) || 60);
      stopOtpCooldown(false);
      otpCooldownUntil = Date.now() + waitSec * 1000;
      if (phoneKey) {
        try { sessionStorage.setItem(`nn_otp_cd_${phoneKey}`, String(otpCooldownUntil)); } catch {}
      }
      const tick = () => {
        const rem = Math.max(0, Math.ceil((otpCooldownUntil - Date.now()) / 1000));
        if (rem <= 0) {
          stopOtpCooldown(false);
          if (sendOtpBtn) {
            sendOtpBtn.disabled = false;
            sendOtpBtn.textContent = translateTextString("Resend OTP", getLang());
          }
          if (otpTimerEl) {
            otpTimerEl.textContent = translateTextString("Didn't receive OTP? You can resend a new OTP now.", getLang());
            otpTimerEl.classList.remove("hidden");
          }
          return;
        }
        if (sendOtpBtn) {
          sendOtpBtn.disabled = true;
          sendOtpBtn.textContent = `${translateTextString("Resend OTP", getLang())} (${rem}s)`;
        }
        if (otpTimerEl) {
          otpTimerEl.textContent = `${translateTextString("Wait 1 minute before requesting a new OTP if previous OTP was not received:", getLang())} ${rem}s`;
          otpTimerEl.classList.remove("hidden");
        }
      };
      tick();
      otpCooldownTimer = setInterval(tick, 1000);
    };

    const updateRegPhoneStatus = () => {
      const val = (regPhoneIn?.value || "").trim();
      if (!val) {
        stopOtpPoll();
        stopOtpCooldown(true);
        if (regPhoneHint) {
          regPhoneHint.className = "hidden text-label-sm text-on-surface-variant";
          regPhoneHint.textContent = "";
        }
        return;
      }
      const chk = validateIndianMobileClient(val);
      if (chk.phone !== verifiedPhoneNorm) {
        stopOtpPoll();
        verifiedPhoneToken = "";
        verifiedPhoneNorm = "";
        if (otpStatus) {
          otpStatus.className = "px-2.5 py-0.5 rounded-full text-label-sm font-mono bg-warning-container text-on-warning-container";
          otpStatus.textContent = translateTextString("Pending OTP", getLang());
        }
      }
      if (chk.ok) {
        try {
          const savedUntil = Number(sessionStorage.getItem(`nn_otp_cd_${chk.phone}`) || "0");
          const rem = Math.ceil((savedUntil - Date.now()) / 1000);
          if (rem > 0 && Date.now() >= otpCooldownUntil) {
            startOtpCooldown(rem, chk.phone);
          } else if (rem <= 0 && otpCooldownUntil <= Date.now()) {
            stopOtpCooldown(true);
          }
        } catch {}
      } else {
        stopOtpCooldown(true);
      }
      if (regPhoneHint) {
        if (chk.ok) {
          regPhoneHint.className = "text-label-sm text-emerald-600 dark:text-emerald-400 font-medium";
          regPhoneHint.textContent = `${translateTextString("Valid +91 Indian Mobile", getLang())} (+91 ${chk.phone})`;
        } else {
          regPhoneHint.className = "text-label-sm text-urgent font-medium";
          regPhoneHint.textContent = translateTextString(chk.msg, getLang());
        }
      }
    };
    regPhoneIn?.addEventListener("input", updateRegPhoneStatus);

    sendOtpBtn?.addEventListener("click", async () => {
      const rawPhone = (regPhoneIn?.value || "").trim();
      const chk = validateIndianMobileClient(rawPhone);
      if (!chk.ok) {
        updateRegPhoneStatus();
        return toast(chk.msg, "warn");
      }
      if (otpCooldownUntil > Date.now()) {
        const rem = Math.max(1, Math.ceil((otpCooldownUntil - Date.now()) / 1000));
        return toast(`Please wait ${rem}s before requesting a new OTP.`, "warn");
      }
      stopOtpPoll();
      let cooldownStarted = false;
      try {
        sendOtpBtn.disabled = true;
        const r = await api("/api/v1/citizen/register/send-otp", {
          method: "POST",
          body: JSON.stringify({ phone: chk.phone })
        });
        verifiedPhoneNorm = "";
        verifiedPhoneToken = "";
        if (otpRow) { otpRow.classList.remove("hidden"); otpRow.classList.add("flex"); }
        startOtpCooldown(Number(r.cooldown_seconds || 60), chk.phone);
        cooldownStarted = true;
        if (otpStatus) {
          otpStatus.className = "px-2.5 py-0.5 rounded-full text-label-sm font-mono bg-warning-container text-on-warning-container";
          otpStatus.textContent = translateTextString("Pending OTP", getLang());
        }
        if (otpPreview) {
          otpPreview.innerHTML = "";
          if (r.needs_telegram_link || r.needs_whatsapp_join || r.otp_queued_for_whatsapp) {
            if (otpIn) otpIn.value = "";
            if (otpStatus) {
              otpStatus.textContent = translateTextString(
                r.whatsapp_enabled && !r.needs_telegram_link ? "WhatsApp Opt-In Required" : "Verify Telegram or WhatsApp",
                getLang()
              );
            }
            const wrap = document.createElement("div");
            wrap.className = "flex flex-wrap items-center justify-between gap-2 font-body";

            const hintP = document.createElement("span");
            hintP.className = "text-label-sm text-on-surface";
            hintP.textContent = translateTextString(
              r.whatsapp_join_code
                ? `Tap below to send "${r.whatsapp_join_code}" on WhatsApp (or verify in Telegram) — your OTP will reply automatically:`
                : (r.whatsapp_enabled
                    ? "Send a quick message once on WhatsApp or verify in Telegram to receive your OTP automatically:"
                    : "Verify mobile once in Telegram to receive OTP:"),
              getLang()
            );
            wrap.appendChild(hintP);

            const btnGroup = document.createElement("div");
            btnGroup.className = "flex flex-wrap items-center gap-2";

            if (r.whatsapp_join_url) {
              const waLink = document.createElement("a");
              waLink.href = r.whatsapp_join_url;
              waLink.target = "_blank";
              waLink.rel = "noopener noreferrer";
              waLink.className = "inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 text-white text-label-sm font-label no-underline shadow-sm hover:bg-emerald-700";
              waLink.innerHTML = `<span class="material-symbols-outlined text-[16px]" aria-hidden="true">chat</span><span>${esc(translateTextString("Open WhatsApp", getLang()))}</span>`;
              btnGroup.appendChild(waLink);
            }
            if (r.bot_url) {
              const link = document.createElement("a");
              link.href = r.bot_url;
              link.target = "_blank";
              link.rel = "noopener noreferrer";
              link.className = "inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-primary text-on-primary text-label-sm font-label no-underline shadow-sm hover:bg-primary-highlight";
              link.innerHTML = `<span class="material-symbols-outlined text-[16px]" aria-hidden="true">send</span><span>${esc(translateTextString("Verify in @Newnivaran_bot", getLang()))}</span>`;
              btnGroup.appendChild(link);
            }
            wrap.appendChild(btnGroup);
            otpPreview.appendChild(wrap);
            otpPreview.classList.remove("hidden");

            const applyDeliveredUi = (st) => {
              stopOtpPoll();
              const via = st.whatsapp_sent ? "WhatsApp" : "Telegram";
              if (otpStatus) {
                otpStatus.className = "px-2.5 py-0.5 rounded-full text-label-sm font-mono bg-success-container text-on-success-container";
                otpStatus.textContent = `${translateTextString(`OTP Sent (${via})`, getLang())} ✓`;
              }
              if (otpPreview) {
                otpPreview.textContent = translateTextString(`Private OTP sent via ${via} to ${st.masked_phone || "+91"}. Enter your 6-digit code.`, getLang());
                otpPreview.classList.remove("hidden");
              }
              toast(`Private OTP sent on ${via} for ${st.masked_phone || chk.phone}`, "success");
              otpIn?.focus();
            };

            let polls = 0;
            otpPollTimer = setInterval(async () => {
              polls += 1;
              if (polls > 55) { stopOtpPoll(); return; }
              try {
                const st = await api(`/api/v1/citizen/register/otp-status?phone=${encodeURIComponent(chk.phone)}`);
                if (st?.otp_sent) applyDeliveredUi(st);
              } catch {}
            }, 2200);
          } else if (r.delivery_channel === "whatsapp_twilio" || r.delivery_channel === "whatsapp_and_telegram") {
            const via = r.delivery_channel === "whatsapp_and_telegram" ? "WhatsApp & Telegram" : "WhatsApp";
            if (otpStatus) {
              otpStatus.className = "px-2.5 py-0.5 rounded-full text-label-sm font-mono bg-success-container text-on-success-container";
              otpStatus.textContent = `${translateTextString(`OTP Sent (${via})`, getLang())} ✓`;
            }
            otpPreview.textContent = translateTextString(`Private OTP sent via ${via} to ${r.masked_phone || "+91"}. Check your messages and enter the 6-digit code.`, getLang());
            otpPreview.classList.remove("hidden");
          } else if (r.delivery_channel === "telegram_bot" || r.delivery_channel === "telegram_gateway") {
            if (otpStatus) {
              otpStatus.className = "px-2.5 py-0.5 rounded-full text-label-sm font-mono bg-success-container text-on-success-container";
              otpStatus.textContent = `${translateTextString("OTP Sent (Telegram)", getLang())} ✓`;
            }
            otpPreview.textContent = translateTextString(`Private OTP sent via Telegram Bot to ${r.masked_phone || "+91"}. Check Telegram and enter your 6-digit code.`, getLang());
            otpPreview.classList.remove("hidden");
          } else if (r.demo_otp) {
            otpPreview.textContent = `SMS OTP (${r.masked_phone || "+91"}): ${r.demo_otp}`;
            if (r.bot_url) {
              const sep = document.createTextNode(" • ");
              const link = document.createElement("a");
              link.href = r.bot_url;
              link.target = "_blank";
              link.rel = "noopener noreferrer";
              link.className = "underline text-primary font-semibold";
              link.textContent = translateTextString("Open Telegram Bot", getLang());
              otpPreview.appendChild(sep);
              otpPreview.appendChild(link);
            }
            otpPreview.classList.remove("hidden");
            if (otpIn) otpIn.value = r.demo_otp;
          } else {
            otpPreview.textContent = `OTP sent to ${r.masked_phone || "+91"}`;
            otpPreview.classList.remove("hidden");
          }
        }
        if (r.needs_telegram_link || r.needs_whatsapp_join || r.otp_queued_for_whatsapp) {
          toast("Tap WhatsApp or Telegram once to receive your private OTP automatically.", "warn");
        } else {
          toast(
            r.delivery_channel === "whatsapp_twilio" || r.delivery_channel === "whatsapp_and_telegram"
              ? `Private OTP sent on WhatsApp for ${r.masked_phone || "+91"}`
              : (r.delivery_channel === "telegram_bot" ? `Private OTP sent on Telegram for ${r.masked_phone || "+91"}` : `OTP sent to +91 ${chk.phone}`),
            "success"
          );
          otpIn?.focus();
        }
      } catch (err) {
        const mWait = String(err.message || "").match(/wait\s+(\d+)s/i);
        if (mWait) {
          if (otpRow) { otpRow.classList.remove("hidden"); otpRow.classList.add("flex"); }
          startOtpCooldown(Number(mWait[1]) || 60, chk.phone);
          cooldownStarted = true;
        }
        toast(err.message, "error");
      } finally {
        if (!cooldownStarted && otpCooldownUntil <= Date.now()) {
          sendOtpBtn.disabled = false;
        }
      }
    });

    const verifyOtpNow = async () => {
      const chk = validateIndianMobileClient(regPhoneIn?.value || "");
      if (!chk.ok) { toast(chk.msg, "warn"); return false; }
      const code = (otpIn?.value || "").trim();
      if (!/^\d{6}$/.test(code)) {
        toast("Enter the 6-digit OTP sent to your mobile.", "warn");
        return false;
      }
      try {
        if (verifyOtpBtn) verifyOtpBtn.disabled = true;
        const vr = await api("/api/v1/citizen/register/verify-otp", {
          method: "POST",
          body: JSON.stringify({ phone: chk.phone, otp: code })
        });
        stopOtpPoll();
        stopOtpCooldown(false);
        try { sessionStorage.removeItem(`nn_otp_cd_${chk.phone}`); } catch {}
        verifiedPhoneNorm = chk.phone;
        verifiedPhoneToken = vr.phone_verification_token || "";
        if (otpStatus) {
          otpStatus.className = "px-2.5 py-0.5 rounded-full text-label-sm font-mono bg-success-container text-on-success-container";
          otpStatus.textContent = `${translateTextString("Mobile Verified", getLang())} ✓`;
        }
        toast("Mobile number verified!", "success");
        return true;
      } catch (err) {
        toast(err.message, "error");
        return false;
      } finally {
        if (verifyOtpBtn) verifyOtpBtn.disabled = false;
      }
    };
    verifyOtpBtn?.addEventListener("click", verifyOtpNow);

    const register = async () => {
      const rawPhone = (regPhoneIn?.value || "").trim();
      const chk = validateIndianMobileClient(rawPhone);
      if (!chk.ok) {
        updateRegPhoneStatus();
        return toast(chk.msg, "warn");
      }
      if (!verifiedPhoneToken || verifiedPhoneNorm !== chk.phone) {
        if (otpIn?.value && /^\d{6}$/.test(otpIn.value.trim())) {
          const ok = await verifyOtpNow();
          if (!ok) return;
        } else {
          if (otpRow && otpRow.classList.contains("hidden")) sendOtpBtn?.click();
          return toast("Please verify your Indian mobile number via OTP first.", "warn");
        }
      }
      const payload = {
        full_name: (document.getElementById("citizen-reg-name") || qs('#panel-register input[type="text"]'))?.value.trim() || "",
        phone: chk.phone,
        password: (document.getElementById("citizen-reg-password") || qs('#panel-register input[type="password"]'))?.value || "",
        taluka: document.getElementById("citizen-reg-taluka")?.value || "Nanded",
        preferred_language: document.getElementById("citizen-reg-lang")?.value || "mr",
        is_senior: Boolean(document.getElementById("senior-reg-check")?.checked),
        require_otp: true,
        phone_verification_token: verifiedPhoneToken
      };
      try {
        const res = await api("/api/v1/citizen/register", { method: "POST", body: JSON.stringify(payload) });
        try {
          localStorage.removeItem(STORAGE_ACTIVE_GID);
          const finalLang = res?.citizen?.preferred_language || payload.preferred_language || "mr";
          localStorage.setItem("nn_user_pref_lang", finalLang);
          applyLang(finalLang);
          if (payload.is_senior) {
            localStorage.setItem(STORAGE_SENIOR, "1");
            document.body.classList.add("nn-senior-mode");
          }
          sessionStorage.removeItem(STORAGE_PENDING_NEXT);
        } catch {}
        location.replace(nextTarget || "/submit");
      } catch (err) { toast(err.message, "error"); }
    };
    (document.getElementById("citizen-reg-submit") || qs("#panel-register button"))?.addEventListener("click", register);
    (document.getElementById("citizen-reg-password") || qs('#panel-register input[type="password"]'))?.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); register(); } });
  }

  function isVideoKey(keyOrName) {
    return /\.(webm|mp4|mov)$/i.test(String(keyOrName || ""));
  }

  function formatGeoTagText(geo) {
    if (!geo) return "";
    const parts = [];
    if (geo.latitude != null && geo.longitude != null) {
      parts.push(`${Number(geo.latitude).toFixed(5)}°, ${Number(geo.longitude).toFixed(5)}°`);
    }
    if (geo.location_label) parts.push(String(geo.location_label));
    if (geo.captured_at) {
      try {
        const d = new Date(geo.captured_at);
        parts.push(new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }).format(d) + " IST");
      } catch {
        parts.push(String(geo.captured_at).slice(0, 16).replace("T", " "));
      }
    }
    return parts.join(" • ");
  }

  window._nnMediaFallback = function (el) {
    if (!el || el.dataset.nnFallbackDone === "1") return;
    el.dataset.nnFallbackDone = "1";
    const href = el.getAttribute("src") || "#";
    const cls = el.getAttribute("class") || "w-full h-24 rounded-lg border border-outline";
    const a = document.createElement("a");
    a.href = href;
    a.target = "_blank";
    a.rel = "noopener";
    a.className = `${cls} bg-surface-variant flex flex-col items-center justify-center gap-1 text-[11px] font-label text-on-surface-variant px-2 text-center`;
    a.innerHTML = `<span class="material-symbols-outlined text-[20px] opacity-70">broken_image</span><span>Open attachment</span>`;
    el.replaceWith(a);
  };

  function renderEvidenceMediaHtml(key, title, cls = "w-full h-40 object-cover rounded-md border border-outline", opts = {}) {
    if (opts.availableSet && !opts.availableSet.has(key)) {
      return `<div class="${cls} bg-surface-variant/70 flex flex-col items-center justify-center gap-1 text-[11px] font-label text-on-surface-variant px-2 text-center select-none"><span class="material-symbols-outlined text-[20px] opacity-65">inventory_2</span><span>Archived attachment</span></div>`;
    }
    const url = `/uploads/${encodeURIComponent(key)}`;
    const preloadMode = opts.preload || "metadata";
    const media = isVideoKey(key)
      ? `<video src="${url}" controls playsinline preload="${esc(preloadMode)}" class="${cls} bg-black" onerror="window._nnMediaFallback&&window._nnMediaFallback(this)"></video>`
      : `<img src="${url}" alt="${esc(title)}" loading="lazy" decoding="async" class="${cls} bg-surface-variant" onerror="window._nnMediaFallback&&window._nnMediaFallback(this)">`;
    const inlineGeo = opts.geoMap && Object.prototype.hasOwnProperty.call(opts.geoMap, key) ? opts.geoMap[key] : undefined;
    const inlineGeoTxt = inlineGeo ? formatGeoTagText(inlineGeo) : "";
    const skipHydrate = opts.geoMap ? ' data-geo-hydrated="1"' : "";
    const badgeCls = inlineGeoTxt ? "" : "hidden ";
    return `${media}<div data-geo-meta-key="${esc(key)}"${skipHydrate} class="${badgeCls}mt-1 px-2 py-1 rounded bg-emerald-500/15 border border-emerald-500/35 text-[11px] font-mono text-emerald-700 dark:text-emerald-300 flex items-center gap-1"><span class="material-symbols-outlined text-[13px] shrink-0">location_on</span><span data-geo-meta-text class="truncate">${esc(inlineGeoTxt)}</span></div>`;
  }

  async function hydrateGeoTagBadges(container) {
    if (!container) return;
    const nodes = qsa("[data-geo-meta-key]", container).filter((el) => el.dataset.geoHydrated !== "1");
    if (!nodes.length) return;
    await Promise.allSettled(nodes.map(async (el) => {
      const key = el.dataset.geoMetaKey;
      if (!key) return;
      el.dataset.geoHydrated = "1";
      try {
        const res = await fetch(`/api/v1/uploads/${encodeURIComponent(key)}/meta`, { credentials: "same-origin" });
        if (!res.ok) return;
        const data = await res.json();
        const txt = formatGeoTagText(data?.geo_tag);
        if (txt) {
          const span = el.querySelector("[data-geo-meta-text]");
          if (span) span.textContent = txt;
          el.classList.remove("hidden");
        }
      } catch {}
    }));
  }

  async function initSubmitChat() {
    const input = document.getElementById("chat-input") || qs('main input[type="text"]');
    const sendBtn = document.getElementById("send-btn");
    const msgs = document.getElementById("chat-messages");
    const deptSel = document.getElementById("draft-department");
    const deptBanner = document.getElementById("submit-dept-banner");
    const deptBannerImg = document.getElementById("submit-dept-img");
    const deptBannerCode = document.getElementById("submit-dept-code");
    const deptBannerName = document.getElementById("submit-dept-name");
    const deptClearBtn = document.getElementById("submit-dept-clear");
    const catSel = document.getElementById("draft-category") || qs("aside select");
    const sumEl = document.getElementById("draft-summary") || qs("aside textarea");
    const sumBadge = document.getElementById("draft-summary-badge");
    const talEl = document.getElementById("draft-taluka");
    const wardSel = document.getElementById("draft-ward");
    const h3El = document.getElementById("draft-h3");
    const compBox = document.getElementById("draft-completeness");
    const submitBtn = document.getElementById("intake-submit-btn");
    const attachBtn = document.getElementById("intake-attach-btn");
    const draftAttachBtn = document.getElementById("draft-attach-btn");
    const intakeCamBtn = document.getElementById("intake-camera-btn");
    const draftCamBtn = document.getElementById("draft-camera-btn");
    const draftAttSection = document.getElementById("draft-attachments-section");
    const draftAttList = document.getElementById("draft-attachments-list");
    const draftAttCount = document.getElementById("draft-attachments-count");
    const talukaBtn = document.getElementById("intake-taluka-btn");
    const draftMapBtn = document.getElementById("draft-open-map-btn");
    const inlineMicBtn = document.getElementById("inline-mic-btn");
    const inlineVoiceStatus = document.getElementById("inline-voice-status");
    const DRAFT_SESSION_KEY = "nn_active_draft_id";
    let activeLang = getLang(), attachmentKeys = [], attachedItems = [], latestDraft = null, chosenLocality = "";
    let pinnedLocation = null;
    let livePreviewTimer = null, previewSeq = 0, summaryManuallyEdited = false, categoryManuallySelected = false;
    let activeDraftId = sessionStorage.getItem(DRAFT_SESSION_KEY) || "";
    let draftSaveInFlight = false, pendingDraftSave = false, submittedSuccess = false;
    let selectedDeptId = "", deptLockedByInput = false, lockedDeptId = "", allCategories = [], allDepartments = [];
    const deptLockBadge = document.getElementById("draft-dept-lock-badge");
    const deptLockHint = document.getElementById("draft-dept-lock-hint");
    let problemChunks = [];
    const history = [];

    function cleanEditableText(val) {
      return String(val || "").replace(/^AI-Generated\s*[•:-]*\s*Unverified:\s*/i, "").trim();
    }

    async function saveSingleDraft(keepalive = false) {
      if (submittedSuccess) return;
      const problemText = (problemChunks.join(". ") || latestDraft?.filtered_problem_text || "").trim();
      const summaryVal = cleanEditableText(sumEl?.value || latestDraft?.editable_summary || problemText);
      if (problemText.length < 3 || summaryVal.length < 2) return;
      const payload = {
        draft_id: activeDraftId || undefined,
        complaint_text: problemText,
        summary: summaryVal,
        category_id: catSel?.value || latestDraft?.category_id || "",
        taluka: (talEl?.value || "Nanded").split(",")[0].trim() || "Nanded",
        locality: (wardSel?.value || chosenLocality || (talEl?.value || "").split(",")[1] || "").trim(),
        attachment_keys: attachmentKeys
      };
      if (keepalive) {
        try {
          fetch("/api/v1/citizen/drafts", {
            method: "POST",
            credentials: "same-origin",
            keepalive: true,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          }).catch(() => {});
        } catch {}
        return;
      }
      if (draftSaveInFlight) { pendingDraftSave = true; return; }
      draftSaveInFlight = true;
      try {
        const res = await api("/api/v1/citizen/drafts", {
          method: "POST",
          body: JSON.stringify(payload)
        });
        if (res?.draft_id) {
          activeDraftId = res.draft_id;
          sessionStorage.setItem(DRAFT_SESSION_KEY, activeDraftId);
        }
      } catch {} finally {
        draftSaveInFlight = false;
        if (pendingDraftSave) { pendingDraftSave = false; saveSingleDraft(false); }
      }
    }

    window.addEventListener("pagehide", () => { if (!submittedSuccess) saveSingleDraft(true); });

    if (sumEl) {
      sumEl.addEventListener("input", () => {
        summaryManuallyEdited = true;
        clearTimeout(livePreviewTimer);
        if (problemChunks.length >= 1) {
          livePreviewTimer = setTimeout(() => saveSingleDraft(false), 900);
        }
      });
    }
    if (catSel) {
      catSel.addEventListener("change", () => {
        if (deptLockedByInput && lockedDeptId && catSel.value) {
          const pickedCat = allCategories.find((c) => c.category_id === catSel.value);
          if (pickedCat && String(pickedCat.responsible_department_id || "").toUpperCase() !== lockedDeptId.toUpperCase()) {
            catSel.value = latestDraft?.category_id || "";
            toast(`Department is locked to ${lockedDeptId} based on your grievance.`, "info");
            return;
          }
        }
        categoryManuallySelected = Boolean(catSel.value);
        if (problemChunks.length >= 1) saveSingleDraft(false);
      });
    }

    function ensureImgVerifyBadge() {
      let box = document.getElementById("draft-img-verify-status");
      if (!box && draftAttList && draftAttList.parentElement) {
        box = document.createElement("div");
        box.id = "draft-img-verify-status";
        box.className = "hidden mt-2 p-2.5 rounded-lg border text-[12px] leading-snug flex flex-col gap-1";
        draftAttList.parentElement.appendChild(box);
      }
      return box;
    }

    let imgVerifySeq = 0;
    async function triggerLiveImageVerify() {
      const box = ensureImgVerifyBadge();
      const imgKeys = attachmentKeys.filter((k) => !isVideoKey(k));
      const textVal = (problemChunks.join(". ") || latestDraft?.filtered_problem_text || sumEl?.value || input?.value || "").trim();
      if (!imgKeys.length || textVal.length < 4) {
        if (box) box.classList.add("hidden");
        return;
      }
      const seq = ++imgVerifySeq;
      if (box) {
        box.className = "mt-2 p-2.5 rounded-lg border border-primary/30 bg-primary-container/60 text-on-primary-container text-[12px] leading-snug flex items-center gap-2";
        box.innerHTML = `<span class="material-symbols-outlined text-[16px] animate-spin">progress_activity</span><span>Scanning attached image with Gemini Vision against your grievance...</span>`;
      }
      try {
        const talParts = (talEl?.value || "Nanded").split(",");
        const res = await api("/api/v1/intake/verify-image", {
          method: "POST",
          body: JSON.stringify({
            attachment_keys: imgKeys,
            complaint_text: textVal,
            summary: cleanEditableText(sumEl?.value || ""),
            category_id: catSel?.value || latestDraft?.category_id || undefined,
            department_id: selectedDeptId || undefined,
            taluka: (talParts[0] || "Nanded").trim() || "Nanded",
            locality: (wardSel?.value || chosenLocality || "").trim(),
            language: activeLang
          })
        });
        if (seq !== imgVerifySeq || !box) return;
        if (!res?.checked) {
          box.classList.add("hidden");
          return;
        }
        const score = Number(res.match_score ?? 0);
        const thr = Number(res.threshold ?? 70);
        if (res.auto_resolved_fake) {
          box.className = "mt-2 p-2.5 rounded-lg border border-urgent/50 bg-urgent-container text-on-urgent-container text-[12px] leading-snug flex flex-col gap-1";
          box.innerHTML = `<div class="flex items-center gap-1.5 font-label font-semibold"><span class="material-symbols-outlined text-[16px]">warning</span><span>Fake / Unrelated Image Detected (${score}% match &lt; ${thr}%)</span></div><p class="opacity-90">${esc(res.comparison_reason || res.image_description || "Image does not match your grievance.")}</p><p class="text-[11px] font-medium">If submitted with this photo, the grievance will be automatically marked Resolved and you will be asked to submit a new grievance with a correct image.</p>`;
        } else {
          box.className = "mt-2 p-2.5 rounded-lg border border-emerald-500/40 bg-emerald-500/15 text-emerald-800 dark:text-emerald-200 text-[12px] leading-snug flex flex-col gap-0.5";
          box.innerHTML = `<div class="flex items-center gap-1.5 font-label font-semibold"><span class="material-symbols-outlined text-[16px]">verified</span><span>Gemini Image Verified • ${score}% Match (≥ ${thr}%)${res.geo_tagged ? " • Geo-Tagged" : ""}</span></div><p class="opacity-90">${esc(res.comparison_reason || res.image_description || "Photo matches your grievance.")}</p>`;
        }
      } catch {
        if (box) box.classList.add("hidden");
      }
    }

    function renderDraftAttachments() {
      attachmentKeys = attachedItems.map((it) => it.key).filter(Boolean);
      if (draftAttCount) draftAttCount.textContent = String(attachedItems.length);
      if (!draftAttList) return;
      if (!attachedItems.length) {
        draftAttList.innerHTML = `<span class="col-span-2 text-label-sm text-on-surface-variant">No evidence attached yet. Click Geo-Tagged Camera to capture GPS + Date/Time stamped proof, or Attach File to upload.</span>`;
        const vBox = document.getElementById("draft-img-verify-status");
        if (vBox) vBox.classList.add("hidden");
        return;
      }
      draftAttList.innerHTML = attachedItems.map((item, idx) => {
        const src = esc(item.previewUrl || item.url || ("/uploads/" + item.key));
        const isVid = item.mediaType === "video" || isVideoKey(item.key || item.name);
        const thumb = isVid
          ? `<video src="${src}" muted playsinline preload="metadata" class="w-12 h-12 rounded object-cover shrink-0 border border-outline bg-black"></video>`
          : `<img src="${src}" alt="Attached evidence ${idx + 1}" class="w-12 h-12 rounded object-cover shrink-0 border border-outline">`;
        const geoBadge = item.geoTag
          ? `<span class="inline-flex items-center gap-0.5 text-[10px] font-mono text-emerald-600 dark:text-emerald-300"><span class="material-symbols-outlined text-[11px]">location_on</span>GPS • Geo-Tagged</span>`
          : "";
        return `
        <div class="relative rounded-md border border-outline bg-surface-card p-1.5 flex items-center gap-2 overflow-hidden">
          ${thumb}
          <div class="min-w-0 flex-1">
            <span class="block text-[11px] font-label text-on-surface truncate">${esc(item.name || item.key)}</span>
            <span class="block text-[10px] font-mono text-on-surface-variant">${isVid ? "Video" : "Photo"} • ${item.sizeKb ? esc(item.sizeKb) + " KB" : "Ready"}</span>
            ${geoBadge}
          </div>
          <button type="button" data-rm-att="${idx}" aria-label="Remove attachment" class="p-1 rounded-full hover:bg-urgent-container text-on-urgent-container shrink-0"><span class="material-symbols-outlined text-[15px]">close</span></button>
        </div>`;
      }).join("");
      qsa("[data-rm-att]", draftAttList).forEach((btn) => {
        btn.addEventListener("click", () => {
          const i = Number(btn.dataset.rmAtt);
          if (!Number.isNaN(i)) attachedItems.splice(i, 1);
          renderDraftAttachments();
          if (problemChunks.length >= 1) saveSingleDraft(false);
        });
      });
    }

    async function handlePhotoUploadFile(file, geoTag = null) {
      if (!file) return;
      const localUrl = URL.createObjectURL(file);
      const fd = new FormData();
      fd.append("file", file);
      if (geoTag) {
        if (geoTag.latitude != null) fd.append("latitude", String(geoTag.latitude));
        if (geoTag.longitude != null) fd.append("longitude", String(geoTag.longitude));
        if (geoTag.accuracy_m != null) fd.append("accuracy_m", String(geoTag.accuracy_m));
        if (geoTag.captured_at) fd.append("captured_at", String(geoTag.captured_at));
        if (geoTag.location_label) fd.append("location_label", String(geoTag.location_label));
        fd.append("source", geoTag.source || "geo_camera");
      }
      try {
        const up = await api("/api/v1/uploads/media", { method: "POST", body: fd });
        const isVid = up.media_type === "video" || isVideoKey(up.attachment_key);
        attachedItems.push({
          key: up.attachment_key,
          url: up.url,
          previewUrl: localUrl,
          name: file.name || up.attachment_key,
          mediaType: isVid ? "video" : "image",
          geoTag: up.geo_tag || geoTag || null,
          sizeKb: Math.max(1, Math.round((up.size_bytes || file.size || 1024) / 1024))
        });
        if (up.geo_tag && up.geo_tag.latitude != null && up.geo_tag.longitude != null) {
          const near = window.NewNivaranLeaflet?.nearestTalukaAndWard
            ? window.NewNivaranLeaflet.nearestTalukaAndWard(Number(up.geo_tag.latitude), Number(up.geo_tag.longitude))
            : { taluka: geoTag?.taluka || "Nanded", locality: "" };
          syncSelectedLocation(near.taluka || geoTag?.taluka || "Nanded", near.locality || wardSel?.value || "", {
            lat: Number(up.geo_tag.latitude),
            lng: Number(up.geo_tag.longitude),
            source: "geo_camera"
          });
        } else if (geoTag?.taluka && !wardSel?.value) {
          syncSelectedLocation(geoTag.taluka, "");
        }
        renderDraftAttachments();
        const geoNote = up.geo_tag ? ` • GPS ${formatGeoTagText(up.geo_tag)}` : "";
        appendMsg("user", `Attached ${isVid ? "geo-tagged video" : (up.geo_tag ? "geo-tagged photo" : "evidence file")} (${Math.round((up.size_bytes || 0) / 1024)} KB)${geoNote}`, up.geo_tag ? "Geo-Tagged Evidence Added" : "Evidence Added to Draft");
        toast(`${isVid ? "Video" : "Photo"}${up.geo_tag ? " (geo-tagged)" : ""} attached to Ticket Draft.`, "success");
        if (problemChunks.length >= 1) saveSingleDraft(false);
        if (!isVid) triggerLiveImageVerify();
      } catch (e) {
        URL.revokeObjectURL(localUrl);
        toast(e.message, "error");
      }
    }

    function populateWardsForTaluka(tal, selectedWard = "") {
      if (!wardSel) return;
      const list = window.NewNivaranMap?.getWardsForTaluka
        ? window.NewNivaranMap.getWardsForTaluka(tal)
        : [];
      wardSel.innerHTML = `<option value="">Select Ward / Locality (${esc(tal)})...</option>` +
        list.map((w) => `<option value="${esc(w.name)}">${esc(w.code)} — ${esc(w.name)} (${esc(w.note)})</option>`).join("");
      if (selectedWard) {
        const hit = list.find((w) => w.name.toLowerCase() === selectedWard.toLowerCase() || `${w.code} — ${w.name}`.toLowerCase() === selectedWard.toLowerCase());
        if (hit) wardSel.value = hit.name;
        else {
          const opt = Object.assign(document.createElement("option"), { value: selectedWard, textContent: selectedWard });
          wardSel.appendChild(opt);
          wardSel.value = selectedWard;
        }
      }
      if (getLang() !== "en") window.NewNivaranI18n?.translateElement?.(wardSel, getLang());
    }

    if (talEl) {
      if (talEl.tagName === "SELECT") {
        talEl.innerHTML = TALUKAS.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
        talEl.value = "Nanded";
        populateWardsForTaluka("Nanded", "");
        talEl.addEventListener("change", () => {
          chosenLocality = "";
          populateWardsForTaluka(talEl.value || "Nanded", "");
          if (talukaBtn) talukaBtn.innerHTML = `<span class="material-symbols-outlined text-[15px] text-primary">map</span><span>${esc(talEl.value)}</span>`;
          if (h3El) h3El.textContent = `${talEl.value} Grid`;
          if (problemChunks.length >= 1) saveSingleDraft(false);
        });
      } else {
        const dl = Object.assign(document.createElement("datalist"), { id: "nn-taluka-list" });
        TALUKAS.forEach((t) => dl.appendChild(Object.assign(document.createElement("option"), { value: t })));
        document.body.appendChild(dl);
        talEl.setAttribute("list", "nn-taluka-list");
      }
    }
    if (wardSel) {
      wardSel.addEventListener("change", () => {
        chosenLocality = wardSel.value || "";
        const curT = (talEl?.value || "Nanded").split(",")[0].trim() || "Nanded";
        const label = chosenLocality ? `${curT}, ${chosenLocality}` : curT;
        if (talukaBtn) talukaBtn.innerHTML = `<span class="material-symbols-outlined text-[15px] text-primary">map</span><span>${esc(label)}</span>`;
        if (h3El) h3El.textContent = `${curT} Grid${chosenLocality ? " • " + chosenLocality : ""}`;
        if (problemChunks.length >= 1) saveSingleDraft(false);
      });
    }
    if (catSel || deptSel) {
      try {
        const [catsResp, deptsResp] = await Promise.all([
          api("/api/categories"),
          api("/api/departments").catch(() => ({ items: [] })),
        ]);
        allCategories = catsResp.items || [];
        allDepartments = deptsResp.items || [];
      } catch {}
    }

    function populateCategoriesForDept(deptId = "", preserveCurrentCat = false) {
      if (!catSel) return;
      const cleanDept = String(deptId || "").trim().toUpperCase();
      const prevVal = preserveCurrentCat ? catSel.value : "";
      const matching = cleanDept
        ? allCategories.filter((c) => (c.responsible_department_id || "").toUpperCase() === cleanDept)
        : allCategories;
      const pool = matching.length ? matching : allCategories;
      catSel.innerHTML = `<option value="">${cleanDept && matching.length ? `Auto-match inside ${esc(cleanDept)}...` : "Auto-detect from your message..."}</option>` +
        pool.map((c) => `<option value="${esc(c.category_id)}">${esc(c.category_id)} • ${esc(c.category)} — ${esc(c.subcategory)} (${esc(c.responsible_department_id)})</option>`).join("");
      if (prevVal && pool.some((c) => c.category_id === prevVal)) {
        catSel.value = prevVal;
      } else if (cleanDept && matching.length === 1) {
        catSel.value = matching[0].category_id;
        categoryManuallySelected = true;
      } else if (cleanDept && matching.length > 1) {
        catSel.value = matching[0].category_id;
      }
      if (getLang() !== "en") window.NewNivaranI18n?.translateElement?.(catSel, getLang());
    }

    if (deptSel) {
      deptSel.innerHTML = `<option value="">Auto-detect department...</option>` +
        allDepartments.map((d) => `<option value="${esc(d.department_id)}">${esc(d.department_id)} • ${esc(d.department_name)}</option>`).join("");
    }
    populateCategoriesForDept("", false);

    function applyDepartmentSelection(deptId = "", opts = {}) {
      const cleanDept = String(deptId || "").trim().toUpperCase();
      const deptObj = allDepartments.find((d) => (d.department_id || "").toUpperCase() === cleanDept);
      selectedDeptId = deptObj ? deptObj.department_id : (cleanDept || "");
      if (deptSel) deptSel.value = selectedDeptId;
      populateCategoriesForDept(selectedDeptId, Boolean(opts.preserveCat));

      if (deptBanner) {
        if (selectedDeptId) {
          deptBanner.classList.remove("hidden");
          if (deptBannerImg) {
            deptBannerImg.src = deptObj?.banner_url || `/static/img/departments/${encodeURIComponent(selectedDeptId)}.webp`;
            deptBannerImg.alt = deptObj?.department_name || selectedDeptId;
          }
          if (deptBannerCode) deptBannerCode.textContent = selectedDeptId;
          if (deptBannerName) deptBannerName.textContent = deptObj?.department_name || selectedDeptId;
        } else {
          deptBanner.classList.add("hidden");
        }
      }

      if (input) {
        input.placeholder = selectedDeptId && deptObj
          ? `Describe your problem & area for ${deptObj.department_name} (e.g. issue in Vazirabad, Nanded)...`
          : "Type or tap Mic to speak in Marathi, Hindi, Hinglish, Minglish, or English...";
      }

      qsa('a[href^="/submit/voice"]').forEach((lnk) => {
        lnk.href = selectedDeptId ? `/submit/voice?dept=${encodeURIComponent(selectedDeptId)}` : "/submit/voice";
      });
      if (getLang() !== "en") translateAllDom(getLang());
    }

    function setDepartmentLockState(isLocked, deptId = "", deptName = "") {
      deptLockedByInput = Boolean(isLocked && deptId);
      lockedDeptId = deptLockedByInput ? String(deptId).trim().toUpperCase() : "";
      if (deptSel) {
        deptSel.disabled = deptLockedByInput;
        deptSel.setAttribute("aria-readonly", deptLockedByInput ? "true" : "false");
        deptSel.title = deptLockedByInput
          ? `Locked to ${deptName || lockedDeptId} based on your grievance input`
          : "Select department manually if no grievance has been entered yet";
      }
      if (deptLockBadge) deptLockBadge.classList.toggle("hidden", !deptLockedByInput);
      if (deptLockHint) deptLockHint.classList.toggle("hidden", !deptLockedByInput);
      if (deptClearBtn) deptClearBtn.classList.toggle("hidden", deptLockedByInput);
      const bannerSub = deptBanner ? qs("p", deptBanner) : null;
      if (bannerSub) {
        bannerSub.textContent = deptLockedByInput
          ? "Department auto-locked from your grievance input."
          : "Department Selected — Just type or speak your problem and area below.";
      }
    }

    deptSel?.addEventListener("change", () => {
      if (deptLockedByInput && lockedDeptId) {
        deptSel.value = lockedDeptId;
        toast("Department is locked based on your grievance input.", "info");
        return;
      }
      categoryManuallySelected = false;
      applyDepartmentSelection(deptSel.value || "");
      if (problemChunks.length >= 1) saveSingleDraft(false);
    });
    deptClearBtn?.addEventListener("click", () => {
      if (deptLockedByInput && lockedDeptId) {
        toast("Department cannot be changed after grievance input is analyzed.", "info");
        return;
      }
      categoryManuallySelected = false;
      applyDepartmentSelection("");
    });

    const qParams = new URLSearchParams(location.search);
    const qpDept = (qParams.get("dept") || qParams.get("department") || "").trim().toUpperCase();
    const qpCat = (qParams.get("cat") || "").trim().toUpperCase();
    const qpTal = (qParams.get("taluka") || "").trim();
    const qpLoc = (qParams.get("locality") || "").trim();
    if (qpDept) {
      applyDepartmentSelection(qpDept, { preserveCat: Boolean(qpCat) });
    }
    if (qpCat && catSel) {
      catSel.value = qpCat;
      categoryManuallySelected = true;
      const catRow = allCategories.find((c) => c.category_id === qpCat);
      if (catRow && !qpDept) applyDepartmentSelection(catRow.responsible_department_id, { preserveCat: true });
    }
    const syncSelectedLocation = (tal, loc = "", coordsOpt = null) => {
      const cleanTal = (tal || "Nanded").split(",")[0].trim() || "Nanded";
      const matchTal = TALUKAS.find((t) => t.toLowerCase() === cleanTal.toLowerCase()) || cleanTal;
      chosenLocality = loc || "";
      const label = chosenLocality ? `${matchTal}, ${chosenLocality}` : matchTal;
      if (talEl) {
        talEl.value = talEl.tagName === "SELECT" ? matchTal : label;
      }
      populateWardsForTaluka(matchTal, chosenLocality);
      if (coordsOpt && Number.isFinite(Number(coordsOpt.lat)) && Number.isFinite(Number(coordsOpt.lng))) {
        pinnedLocation = {
          lat: Number(Number(coordsOpt.lat).toFixed(6)),
          lng: Number(Number(coordsOpt.lng).toFixed(6)),
          taluka: matchTal,
          locality: chosenLocality,
          source: coordsOpt.source || "map_pin"
        };
      } else if (window.NewNivaranLeaflet?.resolveLocationFromText) {
        const autoPin = window.NewNivaranLeaflet.resolveLocationFromText("", matchTal, chosenLocality);
        pinnedLocation = {
          lat: autoPin.lat,
          lng: autoPin.lng,
          taluka: autoPin.taluka || matchTal,
          locality: chosenLocality || autoPin.locality || "",
          source: "voice_text_auto"
        };
      }
      const pinTag = pinnedLocation ? ` • ${pinnedLocation.lat.toFixed(4)}°N` : "";
      if (talukaBtn) talukaBtn.innerHTML = `<span class="material-symbols-outlined text-[15px] text-primary">location_on</span><span>${esc(label)}</span>`;
      if (draftMapBtn) draftMapBtn.innerHTML = `<span class="inline-flex items-center gap-1"><span class="material-symbols-outlined text-[14px]">location_on</span>Live Map</span>`;
      if (h3El) h3El.textContent = `${matchTal}${chosenLocality ? " • " + chosenLocality : ""}${pinTag}`;
    };
    if (qpTal) syncSelectedLocation(qpTal, qpLoc);

    document.addEventListener("nn-lang-changed", (e) => {
      if (e?.detail?.lang) activeLang = normalizeLangCode(e.detail.lang);
    });
    qsa(".lang-btn, [data-lang], [data-nn-dd-lang]").forEach((b) => b.addEventListener("click", () => { activeLang = normalizeLangCode(b.dataset.lang || b.dataset.nnDdLang || b.id?.replace("lang-", "") || "mr"); }));

    const appendMsg = (role, txt, badge = "") => {
      if (!msgs) return;
      const d = document.createElement("div");
      d.className = role === "user"
        ? "ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-primary text-on-primary px-4 py-3 text-body-md shadow-sm"
        : "mr-auto max-w-[90%] rounded-2xl rounded-bl-sm bg-surface border border-outline px-4 py-3 text-body-md";
      d.innerHTML = `${badge ? `<div class="font-mono text-label-sm opacity-80 mb-1 flex items-center justify-between gap-2"><span>${esc(badge)}</span></div>` : ""}<p class="whitespace-pre-wrap">${esc(txt)}</p>`;
      if (role !== "user") {
        const spk = document.createElement("button");
        spk.type = "button";
        spk.className = "mt-1.5 inline-flex items-center gap-1 text-label-sm font-label text-primary hover:underline";
        spk.innerHTML = '<span class="material-symbols-outlined text-[15px]">volume_up</span><span>Listen</span>';
        spk.addEventListener("click", () => speakText(txt, activeLang));
        d.appendChild(spk);
      }
      msgs.appendChild(d);
      msgs.scrollTop = msgs.scrollHeight;
    };

    if (attachBtn || draftAttachBtn) {
      const fi = Object.assign(document.createElement("input"), { type: "file", accept: "image/jpeg,image/png,image/webp,video/webm,video/mp4", multiple: true, className: "hidden" });
      document.body.appendChild(fi);
      attachBtn?.addEventListener("click", () => fi.click());
      draftAttachBtn?.addEventListener("click", () => fi.click());
      fi.addEventListener("change", async () => {
        for (const f of Array.from(fi.files || [])) {
          await handlePhotoUploadFile(f);
        }
        fi.value = "";
      });
    }
    const openIntakeGeoCam = (e) => {
      e?.preventDefault?.();
      e?.stopPropagation?.();
      if (!window.NewNivaranGeoCamera?.open) return toast("Geo-Tagged Camera module is loading — try again.", "warn");
      window.NewNivaranGeoCamera.open({
        anchorTarget: document.getElementById("draft-panel") || draftAttSection?.closest("aside") || undefined,
        taluka: (talEl?.value || "Nanded").split(",")[0].trim() || "Nanded",
        ward: wardSel?.value || chosenLocality || "",
        onCapture: async (file, meta) => { await handlePhotoUploadFile(file, meta); }
      });
    };
    if (intakeCamBtn && !intakeCamBtn.dataset.nnCamBound) {
      intakeCamBtn.dataset.nnCamBound = "1";
      intakeCamBtn.addEventListener("click", openIntakeGeoCam);
    }
    if (draftCamBtn && !draftCamBtn.dataset.nnCamBound) {
      draftCamBtn.dataset.nnCamBound = "1";
      draftCamBtn.addEventListener("click", openIntakeGeoCam);
    }
    if (draftAttSection) {
      draftAttSection.addEventListener("dragover", (e) => { e.preventDefault(); draftAttSection.classList.add("border-primary"); });
      draftAttSection.addEventListener("dragleave", () => draftAttSection.classList.remove("border-primary"));
      draftAttSection.addEventListener("drop", async (e) => {
        e.preventDefault();
        draftAttSection.classList.remove("border-primary");
        for (const f of Array.from(e.dataTransfer?.files || [])) {
          await handlePhotoUploadFile(f);
        }
      });
    }

    const openLocationMap = () => {
      const curTal = (talEl?.value || "Nanded").split(",")[0].trim() || "Nanded";
      const curText = (problemChunks.join(" ") || input?.value || sumEl?.value || "").trim();
      const basePin = pinnedLocation || (window.NewNivaranLeaflet?.resolveLocationFromText
        ? window.NewNivaranLeaflet.resolveLocationFromText(curText, curTal, chosenLocality)
        : { taluka: curTal, locality: chosenLocality });
      if (window.NewNivaranLeaflet?.openLocationModal) {
        const shouldAutoGps = !pinnedLocation || pinnedLocation.source === "taluka_default";
        window.NewNivaranLeaflet.openLocationModal({
          mode: "pick",
          lat: basePin.lat,
          lng: basePin.lng,
          taluka: basePin.taluka || curTal,
          locality: basePin.locality || chosenLocality,
          source: basePin.source || "voice_text_auto",
          autoLocateOnOpen: shouldAutoGps,
          title: "Live Grievance Location Map (Leaflet)",
          onSelect: (picked) => {
            syncSelectedLocation(picked.taluka, picked.locality || "", {
              lat: picked.lat,
              lng: picked.lng,
              source: picked.source || "map_pin"
            });
            toast(`Map pin saved: ${picked.taluka}${picked.locality ? " • " + picked.locality : ""} (${picked.lat.toFixed(4)}°N, ${picked.lng.toFixed(4)}°E)`, "success");
            if (problemChunks.length >= 1) saveSingleDraft(false);
          }
        });
      } else if (window.NewNivaranMap?.openPickerModal) {
        window.NewNivaranMap.openPickerModal({
          currentTaluka: curTal,
          currentLocality: chosenLocality,
          onSelect: (t, l) => syncSelectedLocation(t, l)
        });
      }
    };
    talukaBtn?.addEventListener("click", openLocationMap);
    draftMapBtn?.addEventListener("click", openLocationMap);

    function applyDraftResult(d, rawFallback, isLiveStreaming = false) {
      if (d.problem_relevant === false) {
        if (sumBadge) sumBadge.textContent = "Only Problems Added";
        if (compBox) {
          compBox.className = "p-3 rounded-md border flex flex-col gap-1.5 bg-warning-container border-warning text-on-warning-container";
          compBox.innerHTML = `<span class="text-label-sm font-label">Share Your Problem Only</span><span class="text-label-sm">${esc(d.assistant_reply || "Please describe only the civic or grievance problem so I can build your draft.")}</span>`;
        }
        return false;
      }
      latestDraft = d;
      if (d.filtered_problem_text) {
        problemChunks = [d.filtered_problem_text];
      } else if (rawFallback) {
        const norm = String(rawFallback).trim();
        if (norm && !problemChunks.includes(norm)) problemChunks.push(norm);
      }
      if (d.responsible_department_id && d.category_id && d.department_locked !== false) {
        const autoDeptId = String(d.responsible_department_id).trim().toUpperCase();
        applyDepartmentSelection(autoDeptId, { preserveCat: true });
        setDepartmentLockState(true, autoDeptId, d.responsible_department || autoDeptId);
      } else if (!deptLockedByInput && d.responsible_department_id && !selectedDeptId && deptSel) {
        deptSel.value = d.responsible_department_id;
      }
      if (catSel && d.category_id && (!catSel.value || !categoryManuallySelected || deptLockedByInput)) {
        if (!selectedDeptId || d.sensitive || (d.responsible_department_id || "").toUpperCase() === selectedDeptId.toUpperCase()) {
          catSel.value = d.category_id;
        }
      }
      const cleanSum = cleanEditableText(d.editable_summary || d.ai_summary || d.filtered_problem_text || rawFallback);
      if (sumEl && !summaryManuallyEdited) sumEl.value = cleanSum;
      if (sumBadge) sumBadge.textContent = isLiveStreaming ? "AI Live Summary • Updating" : "AI Summary • Editable";
      if (window.NewNivaranLeaflet?.resolveLocationFromText && (!pinnedLocation || !["gps_live", "map_pin", "geo_camera"].includes(pinnedLocation.source))) {
        const autoLoc = window.NewNivaranLeaflet.resolveLocationFromText(
          `${rawFallback || ""} ${d.filtered_problem_text || ""}`,
          d.broad_location_taluka || (talEl?.value || "Nanded").split(",")[0].trim(),
          wardSel?.value || chosenLocality || d.broad_location_locality || ""
        );
        if (autoLoc.source === "voice_text_auto" || d.broad_location_taluka) {
          syncSelectedLocation(autoLoc.taluka || d.broad_location_taluka || "Nanded", autoLoc.locality || wardSel?.value || chosenLocality || d.broad_location_locality || "", {
            lat: autoLoc.lat,
            lng: autoLoc.lng,
            source: "voice_text_auto"
          });
        }
      } else if (d.broad_location_taluka && (!chosenLocality || !(talEl?.value || "").trim() || d.broad_location_taluka !== "Nanded")) {
        syncSelectedLocation(d.broad_location_taluka, wardSel?.value || chosenLocality || d.broad_location_locality || "");
      }
      updateCompleteness(d);
      window.dispatchEvent(new CustomEvent("nn:draft-updated", {
        detail: {
          category_id: catSel?.value || d.category_id || "",
          taluka: (talEl?.value || d.broad_location_taluka || "Nanded").split(",")[0].trim(),
        }
      }));
      return true;
    }

    async function refreshLiveDraftPreview(rawText) {
      const clean = String(rawText || "").trim();
      if (clean.length < 4) return;
      const mySeq = ++previewSeq;
      if (sumBadge) sumBadge.textContent = "Listening • Filtering Problem...";
      try {
        const talParts = (talEl?.value || "").split(",");
        const d = await api("/api/v1/intake/draft", {
          method: "POST",
          body: JSON.stringify({
            text: clean,
            language: activeLang,
            taluka: (talParts[0] || "").trim(),
            locality: chosenLocality || (talParts[1] || "").trim(),
            department_id: selectedDeptId || undefined,
            history
          })
        });
        if (mySeq !== previewSeq) return;
        applyDraftResult(d, clean, true);
      } catch {}
    }

    function scheduleLiveDraftPreview(rawText) {
      const clean = String(rawText || "").trim();
      clearTimeout(livePreviewTimer);
      if (clean.length >= 6) {
        if (sumBadge) sumBadge.textContent = "Speaking • Analyzing Problem...";
        livePreviewTimer = setTimeout(() => refreshLiveDraftPreview(clean), 750);
      }
    }

    let inlineRec = null;
    inlineMicBtn?.addEventListener("click", async () => {
      if (inlineRec) {
        inlineRec.stopNow();
        inlineRec = null;
        inlineMicBtn.classList.remove("bg-urgent", "animate-pulse");
        inlineMicBtn.classList.add("bg-primary");
        if (inlineVoiceStatus) inlineVoiceStatus.classList.add("hidden");
        return;
      }
      inlineRec = await captureVoice(activeLang, {
        onStart: () => {
          inlineMicBtn.classList.remove("bg-primary");
          inlineMicBtn.classList.add("bg-urgent", "animate-pulse");
          if (inlineVoiceStatus) {
            inlineVoiceStatus.classList.remove("hidden");
            inlineVoiceStatus.textContent = `Listening (${activeLang.toUpperCase()})... Speak your problem — updates this single draft.`;
          }
        },
        onStatus: (s) => { if (inlineVoiceStatus) inlineVoiceStatus.textContent = s; },
        onText: (t) => {
          if (input) input.value = t;
          scheduleLiveDraftPreview(t);
        },
        onEnd: (finalText) => {
          inlineRec = null;
          inlineMicBtn.classList.remove("bg-urgent", "animate-pulse");
          inlineMicBtn.classList.add("bg-primary");
          if (inlineVoiceStatus) inlineVoiceStatus.classList.add("hidden");
          clearTimeout(livePreviewTimer);
          const spoken = (finalText || input?.value || "").trim();
          if (spoken.length >= 3) {
            if (input) input.value = spoken;
            runDraft();
          }
        }
      });
    });

    input?.addEventListener("input", () => scheduleLiveDraftPreview(input.value));

    function updateCompleteness(d) {
      if (!compBox) return;
      const missing = Array.isArray(d.missing_details) ? d.missing_details : [];
      const ok = !d.needs_clarification && missing.length === 0;
      compBox.className = `p-3 rounded-md border flex flex-col gap-1.5 ${ok ? "bg-success-container border-outline text-on-success-container" : "bg-warning-container border-warning text-on-warning-container"}`;
      compBox.innerHTML = `<span class="text-label-sm font-label">${ok ? "Ready to Submit" : `Needs Details (${esc(missing.join(", "))})`}</span>
        <span class="text-label-sm">${ok ? `Routed to ${esc(d.responsible_department_id || "District Cell")} • Single Draft Synced` : esc(d.follow_up_question || "Please add taluka or more issue details.")}</span>`;
    }

    async function runDraft() {
      clearTimeout(livePreviewTimer);
      previewSeq++;
      const raw = (input?.value || "").trim();
      if (raw.length < 3) return toast("Please enter more details.", "warn");
      appendMsg("user", raw, `Citizen • ${activeLang.toUpperCase()}`);
      if (input) input.value = "";
      try {
        if (sendBtn) sendBtn.disabled = true;
        const talParts = (talEl?.value || "").split(",");
        const d = await api("/api/v1/intake/draft", {
          method: "POST",
          body: JSON.stringify({
            text: raw,
            language: activeLang,
            taluka: (talParts[0] || "").trim(),
            locality: chosenLocality || (talParts[1] || "").trim(),
            department_id: selectedDeptId || undefined,
            history
          })
        });
        const accepted = applyDraftResult(d, raw, false);
        const reply = d.assistant_reply || d.follow_up_question || "Draft updated. Review the summary on the right and click Confirm & Submit.";
        appendMsg("assistant", reply, "NewNivaran Assistant");
        if (accepted) {
          history.push({ role: "user", text: d.filtered_problem_text || raw });
          history.push({ role: "assistant", text: reply });
          await saveSingleDraft(false);
          if (attachmentKeys.some((k) => !isVideoKey(k))) triggerLiveImageVerify();
        }
      } catch (err) { toast(err.message, "error"); } finally { if (sendBtn) sendBtn.disabled = false; }
    }

    sendBtn?.addEventListener("click", runDraft);
    input?.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); runDraft(); } });

    const handoff = sessionStorage.getItem("nn_voice_transcript");
    if (handoff && input) {
      try {
        const vp = JSON.parse(handoff);
        sessionStorage.removeItem("nn_voice_transcript");
        if (vp.draft_id) {
          activeDraftId = vp.draft_id;
          sessionStorage.setItem(DRAFT_SESSION_KEY, activeDraftId);
        }
        if (Array.isArray(vp.attachments) && vp.attachments.length) {
          attachedItems = vp.attachments;
          renderDraftAttachments();
        }
        if (vp.taluka) syncSelectedLocation(vp.taluka, vp.locality || "");
        if (vp.category_id && catSel) { catSel.value = vp.category_id; categoryManuallySelected = true; }
        if (vp.language) activeLang = normalizeLangCode(vp.language);
        if (vp.summary && sumEl) {
          sumEl.value = cleanEditableText(vp.summary);
          summaryManuallyEdited = true;
        }
        if (vp.text) { input.value = vp.text; runDraft(); }
      } catch {}
    }

    submitBtn?.addEventListener("click", async () => {
      const textVal = (problemChunks.join(". ") || latestDraft?.filtered_problem_text || latestDraft?.draft?.complaint_text || sumEl?.value || input?.value || "").trim();
      if (textVal.length < 3) return toast("Describe your problem first before submitting.", "warn");
      const isConf = Boolean(latestDraft?.sensitive || latestDraft?.identity_hiding);
      const talParts = (talEl?.value || "Nanded").split(",");
      const selectedTalVal = (talParts[0] || "Nanded").trim() || "Nanded";
      const selectedWardVal = (wardSel?.value || chosenLocality || (talParts[1] || "").trim() || latestDraft?.broad_location_locality || "").trim();
      const resolvedPin = pinnedLocation || (window.NewNivaranLeaflet?.resolveLocationFromText
        ? window.NewNivaranLeaflet.resolveLocationFromText(textVal, selectedTalVal, selectedWardVal)
        : null);
      const mapLocPayload = resolvedPin
        ? { lat: resolvedPin.lat, lng: resolvedPin.lng, taluka: selectedTalVal, locality: selectedWardVal, source: resolvedPin.source || "voice_text_auto" }
        : undefined;
      const draftWithAttachments = latestDraft
        ? { ...latestDraft, ward: selectedWardVal, selected_department_id: selectedDeptId || latestDraft.selected_department_id || undefined, attachment_keys: attachmentKeys, ...(mapLocPayload ? { map_location: mapLocPayload } : {}) }
        : { ward: selectedWardVal, selected_department_id: selectedDeptId || undefined, attachment_keys: attachmentKeys, ...(mapLocPayload ? { map_location: mapLocPayload } : {}) };
      const origSubmitHtml = submitBtn.innerHTML;
      const hasCitizenImages = attachmentKeys.some((k) => !isVideoKey(k));
      try {
        submitBtn.disabled = true;
        submitBtn.classList.add("opacity-60");
        if (hasCitizenImages) {
          submitBtn.innerHTML = `<span class="material-symbols-outlined text-[18px] animate-spin">progress_activity</span><span>Scanning Image &amp; Submitting...</span>`;
        }
        const created = await api(hasCitizenImages ? "/api/grievances?sync=true" : "/api/grievances", {
          method: "POST",
          body: JSON.stringify({
            draft_id: activeDraftId || undefined,
            complaint_text: textVal,
            summary: cleanEditableText(sumEl?.value || "") || textVal,
            language: activeLang,
            detected_language: latestDraft?.detected_language || activeLang,
            broad_location_taluka: selectedTalVal,
            broad_location_locality: selectedWardVal,
            latitude: mapLocPayload ? mapLocPayload.lat : undefined,
            longitude: mapLocPayload ? mapLocPayload.lng : undefined,
            location_source: mapLocPayload ? mapLocPayload.source : undefined,
            category_id: catSel?.value || latestDraft?.category_id || undefined,
            department_id: (deptLockedByInput && lockedDeptId) ? lockedDeptId : (selectedDeptId || undefined),
            priority: latestDraft?.priority || undefined,
            structured_draft: draftWithAttachments,
            attachment_keys: attachmentKeys,
            field_answers: window.NewNivaranExt01 ? window.NewNivaranExt01.getSubmitFieldAnswers() : {},
            confidential: isConf,
            identity_hiding: isConf
          })
        });
        submittedSuccess = true;
        activeDraftId = "";
        sessionStorage.removeItem(DRAFT_SESSION_KEY);
        sessionStorage.removeItem("nn_voice_transcript");
        localStorage.setItem(STORAGE_ACTIVE_GID, created.grievance_id);
        location.href = `/track/${encodeURIComponent(created.grievance_id)}`;
      } catch (err) {
        toast(err.message, "error");
        submitBtn.disabled = false;
        submitBtn.classList.remove("opacity-60");
        submitBtn.innerHTML = origSubmitHtml;
      }
    });
  }

  function initVoiceStudio() {
    const tr = document.getElementById("voice-transcript") || qs("main textarea");
    const st = document.getElementById("voice-status");
    const recBtn = document.getElementById("rerecord-btn");
    const recLabel = document.getElementById("rerecord-label") || (recBtn ? qs("span:last-child", recBtn) : null);
    const talBtn = document.getElementById("voice-taluka-btn");
    const talLbl = document.getElementById("voice-taluka-label");
    const directBtn = document.getElementById("voice-direct-submit-btn");
    const vCat = document.getElementById("voice-draft-cat");
    const vTal = document.getElementById("voice-draft-taluka");
    const vWard = document.getElementById("voice-draft-ward");
    const vSum = document.getElementById("voice-draft-summary");
    const vBadge = document.getElementById("voice-draft-badge");
    const vReady = document.getElementById("voice-draft-readiness");
    const vAttBtn = document.getElementById("voice-attach-btn");
    const vCamBtn = document.getElementById("voice-camera-btn");
    const vAttList = document.getElementById("voice-attachments-list");
    const vAttCount = document.getElementById("voice-attachments-count");
    const DRAFT_SESSION_KEY = "nn_active_draft_id";
    let lang = getLang();
    let activeRec = null;
    let selectedTal = "Nanded", selectedLoc = "";
    const vDeptId = (new URLSearchParams(location.search).get("dept") || "").trim().toUpperCase();
    let vLockedDeptId = "";
    if (vDeptId && vCat) vCat.textContent = `Department Selected: ${vDeptId}`;
    let voiceAttachments = [], latestVoiceDraft = null, vTimer = null, vSeq = 0, vSumManual = false;
    let activeDraftId = sessionStorage.getItem(DRAFT_SESSION_KEY) || "";
    let priorSpokenBase = "", vSubmitted = false;

    const cleanVoiceSum = (v) => String(v || "").replace(/^AI-Generated\s*[•:-]*\s*Unverified:\s*/i, "").trim();

    async function saveVoiceSingleDraft(keepalive = false) {
      if (vSubmitted || !latestVoiceDraft || latestVoiceDraft.problem_relevant === false) return;
      const probTxt = (latestVoiceDraft.filtered_problem_text || tr?.value || "").trim();
      const sumVal = cleanVoiceSum(vSum?.value || latestVoiceDraft.editable_summary || probTxt);
      if (probTxt.length < 3) return;
      const payload = {
        draft_id: activeDraftId || undefined,
        complaint_text: probTxt,
        summary: sumVal,
        category_id: latestVoiceDraft.category_id || "",
        taluka: latestVoiceDraft.broad_location_taluka || selectedTal,
        locality: selectedLoc || latestVoiceDraft.broad_location_locality || "",
        attachment_keys: voiceAttachments.map((a) => a.key).filter(Boolean)
      };
      if (keepalive) {
        try {
          fetch("/api/v1/citizen/drafts", {
            method: "POST", credentials: "same-origin", keepalive: true,
            headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
          }).catch(() => {});
        } catch {}
        return;
      }
      try {
        const res = await api("/api/v1/citizen/drafts", { method: "POST", body: JSON.stringify(payload) });
        if (res?.draft_id) {
          activeDraftId = res.draft_id;
          sessionStorage.setItem(DRAFT_SESSION_KEY, activeDraftId);
        }
      } catch {}
    }

    function syncVoiceWards(tal, ward = "") {
      if (!vWard) return;
      const list = window.NewNivaranMap?.getWardsForTaluka
        ? window.NewNivaranMap.getWardsForTaluka(tal)
        : [];
      vWard.innerHTML = `<option value="">Select Ward (${esc(tal)})...</option>` +
        list.map((w) => `<option value="${esc(w.name)}">${esc(w.code)} — ${esc(w.name)}</option>`).join("");
      if (ward) vWard.value = ward;
    }
    syncVoiceWards(selectedTal, selectedLoc);
    vWard?.addEventListener("change", () => {
      selectedLoc = vWard.value || "";
      if (talLbl) talLbl.textContent = `${selectedTal}${selectedLoc ? " • " + selectedLoc : ""} (Selected)`;
      if (vTal) vTal.textContent = `${selectedTal}${selectedLoc ? " • " + selectedLoc : ""}`;
      if (latestVoiceDraft) saveVoiceSingleDraft(false);
    });

    window.addEventListener("pagehide", () => { if (!vSubmitted) saveVoiceSingleDraft(true); });

    vSum?.addEventListener("input", () => {
      vSumManual = true;
      clearTimeout(vTimer);
      vTimer = setTimeout(() => saveVoiceSingleDraft(false), 900);
    });

    function renderVoiceAttachments() {
      if (vAttCount) vAttCount.textContent = String(voiceAttachments.length);
      if (!vAttList) return;
      vAttList.innerHTML = voiceAttachments.map((item, idx) => {
        const src = esc(item.previewUrl || item.url || ("/uploads/" + item.key));
        const isVid = item.mediaType === "video" || isVideoKey(item.key || item.name);
        const thumb = isVid
          ? `<video src="${src}" muted playsinline preload="metadata" class="w-11 h-11 rounded object-cover shrink-0 border border-outline bg-black"></video>`
          : `<img src="${src}" alt="Draft evidence ${idx + 1}" class="w-11 h-11 rounded object-cover shrink-0 border border-outline">`;
        const geoBadge = item.geoTag
          ? `<span class="block text-[9px] font-mono text-emerald-600 dark:text-emerald-300 truncate">GPS • Geo-Tagged</span>`
          : "";
        return `
        <div class="relative rounded-md border border-outline bg-surface-card p-1.5 flex items-center gap-2">
          ${thumb}
          <div class="min-w-0 flex-1">
            <span class="block text-[11px] font-label text-on-surface truncate">${esc(item.name || item.key)}</span>
            <span class="block text-[10px] font-mono text-on-surface-variant">${isVid ? "Video" : "Photo"} • ${item.sizeKb} KB</span>
            ${geoBadge}
          </div>
          <button type="button" data-v-rm="${idx}" class="p-1 rounded-full hover:bg-urgent-container text-on-urgent-container" aria-label="Remove"><span class="material-symbols-outlined text-[14px]">close</span></button>
        </div>`;
      }).join("");
      qsa("[data-v-rm]", vAttList).forEach((b) => {
        b.addEventListener("click", () => {
          voiceAttachments.splice(Number(b.dataset.vRm), 1);
          renderVoiceAttachments();
        });
      });
    }

    async function handleVoiceMediaFile(f, geoTag = null) {
      if (!f) return;
      const pUrl = URL.createObjectURL(f);
      const fd = new FormData();
      fd.append("file", f);
      if (geoTag) {
        if (geoTag.latitude != null) fd.append("latitude", String(geoTag.latitude));
        if (geoTag.longitude != null) fd.append("longitude", String(geoTag.longitude));
        if (geoTag.accuracy_m != null) fd.append("accuracy_m", String(geoTag.accuracy_m));
        if (geoTag.captured_at) fd.append("captured_at", String(geoTag.captured_at));
        if (geoTag.location_label) fd.append("location_label", String(geoTag.location_label));
        fd.append("source", geoTag.source || "geo_camera");
      }
      try {
        const up = await api("/api/v1/uploads/media", { method: "POST", body: fd });
        const isVid = up.media_type === "video" || isVideoKey(up.attachment_key);
        voiceAttachments.push({
          key: up.attachment_key,
          url: up.url,
          previewUrl: pUrl,
          name: f.name || up.attachment_key,
          mediaType: isVid ? "video" : "image",
          geoTag: up.geo_tag || geoTag || null,
          sizeKb: Math.max(1, Math.round((up.size_bytes || f.size || 1024) / 1024))
        });
        if (geoTag?.taluka && !selectedLoc) {
          selectedTal = geoTag.taluka;
          syncVoiceWards(selectedTal, "");
          if (talLbl) talLbl.textContent = `${selectedTal} (GPS Detected)`;
          if (vTal) vTal.textContent = selectedTal;
        }
        renderVoiceAttachments();
        toast(`${isVid ? "Video" : "Photo"}${up.geo_tag ? " (geo-tagged)" : ""} attached to voice draft.`, "success");
        if (latestVoiceDraft) saveVoiceSingleDraft(false);
      } catch (err) {
        URL.revokeObjectURL(pUrl);
        toast(err.message, "error");
      }
    }

    if (vAttBtn) {
      const vfi = Object.assign(document.createElement("input"), { type: "file", accept: "image/jpeg,image/png,image/webp,video/webm,video/mp4", multiple: true, className: "hidden" });
      document.body.appendChild(vfi);
      vAttBtn.addEventListener("click", () => vfi.click());
      vfi.addEventListener("change", async () => {
        for (const f of Array.from(vfi.files || [])) {
          await handleVoiceMediaFile(f);
        }
        vfi.value = "";
      });
    }
    if (vCamBtn && !vCamBtn.dataset.nnCamBound) {
      vCamBtn.dataset.nnCamBound = "1";
      vCamBtn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (!window.NewNivaranGeoCamera?.open) return toast("Geo-Tagged Camera module is loading — try again.", "warn");
        window.NewNivaranGeoCamera.open({
          anchorTarget: document.getElementById("voice-draft-panel") || undefined,
          taluka: selectedTal,
          ward: selectedLoc,
          onCapture: async (file, meta) => { await handleVoiceMediaFile(file, meta); }
        });
      });
    }

    async function updateVoiceDraft(txt) {
      const clean = String(txt || "").trim();
      if (clean.length < 4) return;
      const mySeq = ++vSeq;
      if (vBadge) vBadge.textContent = "Filtering Problem...";
      try {
        const d = await api("/api/v1/intake/draft", {
          method: "POST",
          body: JSON.stringify({ text: clean, language: lang, taluka: selectedTal, locality: selectedLoc, department_id: vDeptId || undefined })
        });
        if (mySeq !== vSeq) return;
        if (d.problem_relevant === false) {
          if (vBadge) vBadge.textContent = "Only Problems Added";
          if (vReady) vReady.textContent = d.assistant_reply || "Please speak only about your grievance or civic problem.";
          return;
        }
        latestVoiceDraft = d;
        const vAutoDept = String(d.responsible_department_id || "").trim().toUpperCase();
        if (vAutoDept && d.category_id && d.department_locked !== false) vLockedDeptId = vAutoDept;
        if (vCat) {
          vCat.textContent = d.category_id
            ? `${d.category_id} • ${d.subcategory || d.category} (${vAutoDept})${vLockedDeptId ? " • Auto-Locked" : ""}`
            : "Pending Classification";
        }
        const detTal = d.broad_location_taluka || selectedTal;
        if (detTal !== selectedTal) { selectedTal = detTal; syncVoiceWards(selectedTal, selectedLoc || d.broad_location_locality || ""); }
        if (vTal) vTal.textContent = selectedLoc ? `${detTal} • ${selectedLoc}` : detTal;
        if (vSum && !vSumManual) vSum.value = cleanVoiceSum(d.editable_summary || d.filtered_problem_text || clean);
        if (vBadge) vBadge.textContent = "Single Draft Ready • Editable";
        if (vReady) vReady.textContent = d.assistant_reply || d.follow_up_question || "Draft synced with AI classification.";
        await saveVoiceSingleDraft(false);
      } catch {}
    }

    function scheduleVoiceDraft(txt) {
      const clean = String(txt || "").trim();
      clearTimeout(vTimer);
      if (clean.length >= 5) {
        if (vBadge) vBadge.textContent = "Speaking • Analyzing Problem...";
        vTimer = setTimeout(() => updateVoiceDraft(clean), 650);
      }
    }

    tr?.addEventListener("input", () => scheduleVoiceDraft(tr.value));

    document.addEventListener("nn-lang-changed", (e) => {
      if (e?.detail?.lang) lang = normalizeLangCode(e.detail.lang);
    });
    qsa(".voice-lang-btn, .lang-btn, [data-lang], [data-nn-dd-lang]").forEach((b) => b.addEventListener("click", () => {
      lang = normalizeLangCode(b.dataset.lang || b.dataset.nnDdLang || b.id?.replace("lang-", "") || "mr");
    }));

    let voicePinnedLoc = null;
    talBtn?.addEventListener("click", () => {
      const basePin = voicePinnedLoc || (window.NewNivaranLeaflet?.resolveLocationFromText
        ? window.NewNivaranLeaflet.resolveLocationFromText(tr?.value || "", selectedTal, selectedLoc)
        : { taluka: selectedTal, locality: selectedLoc });
      if (window.NewNivaranLeaflet?.openLocationModal) {
        const shouldAutoGps = !voicePinnedLoc && basePin.source === "taluka_default";
        window.NewNivaranLeaflet.openLocationModal({
          mode: "pick",
          lat: basePin.lat,
          lng: basePin.lng,
          taluka: basePin.taluka || selectedTal,
          locality: basePin.locality || selectedLoc,
          source: basePin.source || "voice_text_auto",
          autoLocateOnOpen: shouldAutoGps,
          title: "Live Grievance Location Map (Leaflet)",
          onSelect: (picked) => {
            voicePinnedLoc = picked;
            selectedTal = picked.taluka || "Nanded";
            selectedLoc = picked.locality || "";
            syncVoiceWards(selectedTal, selectedLoc);
            if (talLbl) talLbl.textContent = `${selectedTal}${selectedLoc ? " • " + selectedLoc : ""} (Pinned)`;
            if (vTal) vTal.textContent = `${selectedTal}${selectedLoc ? " • " + selectedLoc : ""}`;
            if ((tr?.value || "").trim().length >= 5) updateVoiceDraft(tr.value);
          }
        });
      } else if (window.NewNivaranMap?.openPickerModal) {
        window.NewNivaranMap.openPickerModal({
          currentTaluka: selectedTal,
          currentLocality: selectedLoc,
          onSelect: (t, l) => {
            selectedTal = t || "Nanded";
            selectedLoc = l || "";
            syncVoiceWards(selectedTal, selectedLoc);
            if (talLbl) talLbl.textContent = `${selectedTal}${selectedLoc ? " • " + selectedLoc : ""} (Selected)`;
            if (vTal) vTal.textContent = `${selectedTal}${selectedLoc ? " • " + selectedLoc : ""}`;
            if ((tr?.value || "").trim().length >= 5) updateVoiceDraft(tr.value);
          }
        });
      }
    });

    recBtn?.addEventListener("click", async () => {
      if (activeRec) {
        activeRec.stopNow();
        activeRec = null;
        if (recLabel) recLabel.textContent = translateTextString("Start Recording", getLang());
        return;
      }
      priorSpokenBase = (tr?.value || "").trim();
      activeRec = await captureVoice(lang, {
        onStart: () => { if (recLabel) recLabel.textContent = translateTextString("Stop Recording", getLang()); },
        onEnd: (finalTxt) => {
          activeRec = null;
          if (recLabel) recLabel.textContent = translateTextString("Speak More / Record", getLang());
          const cur = finalTxt
            ? [priorSpokenBase, finalTxt.trim()].filter(Boolean).join(". ")
            : (tr?.value || "").trim();
          if (tr && cur) tr.value = cur;
          if (cur.length >= 4) updateVoiceDraft(cur);
        },
        onStatus: (s) => { if (st) st.textContent = s; },
        onText: (t) => {
          const combined = [priorSpokenBase, String(t || "").trim()].filter(Boolean).join(". ");
          if (tr) tr.value = combined;
          scheduleVoiceDraft(combined);
        }
      });
    });

    const useBtn = document.getElementById("voice-use-btn") || qs('main a[href="/submit"]');
    if (useBtn && tr) {
      useBtn.addEventListener("click", (e) => {
        e.preventDefault();
        sessionStorage.setItem("nn_voice_transcript", JSON.stringify({
          draft_id: activeDraftId || undefined,
          text: (latestVoiceDraft?.filtered_problem_text || tr.value || "").trim(),
          summary: cleanVoiceSum(vSum?.value || latestVoiceDraft?.editable_summary || ""),
          category_id: latestVoiceDraft?.category_id || "",
          language: lang,
          taluka: selectedTal,
          locality: selectedLoc,
          attachments: voiceAttachments.map((a) => ({
            key: a.key,
            url: a.url || ("/uploads/" + a.key),
            previewUrl: a.url || ("/uploads/" + a.key),
            name: a.name,
            sizeKb: a.sizeKb
          }))
        }));
        location.href = "/submit";
      });
    }

    directBtn?.addEventListener("click", async () => {
      const spoken = (tr?.value || "").trim();
      if (spoken.length < 3) return toast("Please record or type your complaint first.", "warn");
      try {
        directBtn.disabled = true;
        if (st) st.textContent = "Structuring voice complaint with AI...";
        const draft = latestVoiceDraft || await api("/api/v1/intake/draft", {
          method: "POST",
          body: JSON.stringify({ text: spoken, language: lang, taluka: selectedTal, locality: selectedLoc, department_id: vDeptId || undefined })
        });
        if (draft.problem_relevant === false) {
          toast(draft.assistant_reply || "Please speak only about your grievance problem.", "warn");
          if (st) st.textContent = "Only grievance problems can be submitted.";
          directBtn.disabled = false;
          return;
        }
        const attKeys = voiceAttachments.map((a) => a.key).filter(Boolean);
        const vHasImages = attKeys.some((k) => !isVideoKey(k));
        if (vHasImages && st) st.textContent = "Scanning attached image with Gemini Vision & submitting...";
        const isConf = Boolean(draft.sensitive || draft.identity_hiding);
        const vResolvedPin = voicePinnedLoc || (window.NewNivaranLeaflet?.resolveLocationFromText
          ? window.NewNivaranLeaflet.resolveLocationFromText(draft.filtered_problem_text || spoken, draft.broad_location_taluka || selectedTal, selectedLoc || draft.broad_location_locality || "")
          : null);
        const created = await api(vHasImages ? "/api/grievances?sync=true" : "/api/grievances", {
          method: "POST",
          body: JSON.stringify({
            draft_id: activeDraftId || undefined,
            complaint_text: draft.filtered_problem_text || spoken,
            summary: cleanVoiceSum(vSum?.value || draft.editable_summary || "") || draft.filtered_problem_text || spoken,
            language: lang,
            detected_language: draft.detected_language || lang,
            broad_location_taluka: draft.broad_location_taluka || selectedTal,
            broad_location_locality: selectedLoc || draft.broad_location_locality || "",
            latitude: vResolvedPin ? vResolvedPin.lat : undefined,
            longitude: vResolvedPin ? vResolvedPin.lng : undefined,
            location_source: vResolvedPin ? (vResolvedPin.source || "voice_text_auto") : undefined,
            category_id: draft.category_id || undefined,
            department_id: vLockedDeptId || draft.responsible_department_id || vDeptId || undefined,
            priority: draft.priority || undefined,
            structured_draft: { ...draft, selected_department_id: vLockedDeptId || draft.responsible_department_id || vDeptId || undefined, department_locked: Boolean(vLockedDeptId || draft.responsible_department_id), attachment_keys: attKeys },
            attachment_keys: attKeys,
            confidential: isConf,
            identity_hiding: isConf
          })
        });
        vSubmitted = true;
        activeDraftId = "";
        sessionStorage.removeItem(DRAFT_SESSION_KEY);
        sessionStorage.removeItem("nn_voice_transcript");
        localStorage.setItem(STORAGE_ACTIVE_GID, created.grievance_id);
        location.href = `/track/${encodeURIComponent(created.grievance_id)}`;
      } catch (err) {
        toast(err.message, "error");
        directBtn.disabled = false;
      }
    });
  }

  async function initTrackPage() {
    let gid = activeGrievanceId(false);
    const searchIn = document.getElementById("track-search-input") || qs('header input[type="text"]');
    const searchBtn = document.getElementById("track-search-btn");
    const openTrackedId = (rawVal) => {
      const v = normalizeTicketInput(rawVal);
      if (!v) return toast("Enter a valid Track ID (e.g. GRV-00801).", "warn");
      location.href = `/track/${encodeURIComponent(v)}`;
    };
    if (searchIn) {
      if (gid) searchIn.value = gid;
      searchIn.addEventListener("keydown", (e) => e.key === "Enter" && (e.preventDefault(), openTrackedId(searchIn.value)));
      searchBtn?.addEventListener("click", () => openTrackedId(searchIn.value));
    }

    const heroTrackIn = document.getElementById("track-hero-input");
    const heroTrackBtn = document.getElementById("track-hero-btn");
    if (heroTrackIn) {
      if (gid) heroTrackIn.value = gid;
      heroTrackIn.addEventListener("keydown", (e) => e.key === "Enter" && (e.preventDefault(), openTrackedId(heroTrackIn.value)));
      heroTrackBtn?.addEventListener("click", () => openTrackedId(heroTrackIn.value));
    }

    if (!gid) {
      // Load STRICTLY the signed-in citizen's own most recent ticket (never another user's cached localStorage ticket)
      let fallbackGid = "";
      try {
        const mine = await fetch("/api/v1/citizen/grievances", { credentials: "same-origin", cache: "no-store" }).then((r) => (r.ok ? r.json() : null));
        const firstItem = mine?.items?.[0];
        if (firstItem?.grievance_id) fallbackGid = normalizeTicketInput(firstItem.grievance_id);
      } catch {}
      if (fallbackGid) {
        gid = fallbackGid;
        if (searchIn) searchIn.value = gid;
        if (heroTrackIn) heroTrackIn.value = gid;
      } else {
        localStorage.removeItem(STORAGE_ACTIVE_GID);
        return;
      }
    }
    propagateTicketLinks(gid);

    const render = (d) => {
      const setEl = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.textContent = String(v); };
      setEl("track-gid", d.grievance_id);
      const stEl = document.getElementById("track-status");
      if (stEl) { stEl.textContent = d.status; stEl.className = `px-3 py-1 rounded-full font-label text-label-sm ${pillClass(d.status)}`; }
      const maskEl = document.getElementById("track-masked-badge");
      if (maskEl) maskEl.classList.toggle("hidden", !(d.sensitive || d.identity_hiding || d.pii_protected));
      setEl("track-title", d.subcategory || d.category || d.complaint_text?.slice(0, 80) || d.grievance_id);
      const trackDeptEl = document.getElementById("track-dept");
      if (trackDeptEl) {
        const deptLine = `Department: ${d.department_id || "Pending"}${d.department_name ? " • " + d.department_name : ""} • ${d.broad_location_taluka || "Nanded"} Taluka${d.broad_location_locality && d.broad_location_locality !== "PROTECTED" ? " • " + d.broad_location_locality : ""}${d.policy_version ? " • Policy " + d.policy_version : ""}`;
        const mapBtnHtml = window.NewNivaranLeaflet?.renderMapIconButton
          ? window.NewNivaranLeaflet.renderMapIconButton(
              {
                ...(d.map_location || {}),
                taluka: d.broad_location_taluka || "Nanded",
                locality: d.broad_location_locality || "",
                grievanceId: d.grievance_id,
                subtitle: d.subcategory || d.category || "",
                status: d.status,
                priority: d.priority
              },
              { label: "Live Map", compact: true }
            )
          : "";
        trackDeptEl.innerHTML = `<span class="inline-flex flex-wrap items-center gap-2"><span>${esc(deptLine)}</span>${mapBtnHtml}</span>`;
      }
      if (window.NewNivaranExt01 && window.NewNivaranExt01.renderTrackPolicyCard) {
        window.NewNivaranExt01.renderTrackPolicyCard(d);
      }

      const slaTxt = document.getElementById("track-sla-text");
      const slaBar = document.getElementById("track-sla-bar");
      const lang = getLang();
      const formatResolutionStatus = (rec) => {
        const st = String(rec.status || "Submitted");
        const woSt = String(rec.work_orders?.[0]?.work_status || rec.structured_draft?.work_status || "").toUpperCase();
        const slaDays = Math.max(1, Number(rec.sla_days || 5));
        const subDt = rec.submission_date ? new Date(rec.submission_date) : null;
        const dueDt = rec.sla_due_at ? new Date(rec.sla_due_at) : (subDt ? new Date(subDt.getTime() + slaDays * 86400000) : null);
        const locale = lang === "mr" ? "mr-IN" : lang === "hi" ? "hi-IN" : "en-IN";
        const dueStr = dueDt && !Number.isNaN(dueDt.getTime())
          ? dueDt.toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" })
          : "";
        const subStr = subDt && !Number.isNaN(subDt.getTime())
          ? subDt.toLocaleDateString(locale, { day: "numeric", month: "short" })
          : "";
        const slaTag = `${slaDays}d SLA${dueStr ? " • Due " + dueStr : ""}`;
        const geoTag = rec.structured_draft?.geo_verified_proof ? " • Geo-Verified CRITICAL Priority" : (String(rec.priority || "").toUpperCase() === "CRITICAL" ? " • CRITICAL Priority" : "");
        const imgVerRec = rec.image_verification || rec.structured_draft?.image_verification || null;
        if (imgVerRec?.checked && imgVerRec?.auto_resolved_fake) {
          const sc = Number(imgVerRec.match_score ?? 0);
          const thr = Number(imgVerRec.threshold ?? 70);
          return {
            pct: 100,
            cls: "h-full bg-urgent rounded-full transition-all duration-300",
            text: lang === "mr"
              ? `आपोआप सोडवले • चुकीचा/असंबंधित फोटो (${sc}% < ${thr}%)`
              : lang === "hi"
              ? `स्वतः बंद • फर्जी/असंबंधित फोटो (${sc}% < ${thr}%)`
              : `Auto-Resolved — Fake / Unrelated Image (${sc}% < ${thr}%)`
          };
        }
        if (st === "Closed") {
          return {
            pct: 100,
            cls: "h-full bg-success rounded-full transition-all duration-300",
            text: lang === "mr" ? `निराकरण पूर्ण आणि निश्चित (${slaTag})` : lang === "hi" ? `निस्तारण पूर्ण एवं पुष्ट (${slaTag})` : `Completed & Confirmed (${slaTag})`
          };
        }
        if (st === "Resolved") {
          return {
            pct: 92,
            cls: "h-full bg-success rounded-full transition-all duration-300",
            text: lang === "mr" ? `काम पूर्ण — खाली पुष्टी किंवा तक्रार नोंदवा (${slaTag})` : lang === "hi" ? `कार्य पूर्ण — नीचे पुष्टि या आपत्ति करें (${slaTag})` : `Field Work Complete — Confirm or Dispute (${slaTag})`
          };
        }
        if (st === "Disputed") {
          return {
            pct: 55,
            cls: "h-full bg-urgent rounded-full transition-all duration-300",
            text: lang === "mr" ? `पुन्हा तपासणीसाठी वरिष्ठ अधिकाऱ्याकडे (${slaTag})` : lang === "hi" ? `पुनः वरिष्ठ अधिकारी जांच के लिए खोला गया (${slaTag})` : `Reopened & Escalated (${rec.escalation_level || "L2"} • ${slaTag})`
          };
        }
        if (st === "Policy Held" || ((rec.sensitive || rec.identity_hiding) && !["Resolved", "Closed"].includes(st))) {
          return {
            pct: 38,
            cls: "h-full bg-warning rounded-full transition-all duration-300",
            text: lang === "mr" ? `गोपनीय अधिकारी तपासणी अंतर्गत (${slaTag})` : lang === "hi" ? `गोपनीय अधिकारी समीक्षा के अधीन (${slaTag})` : `Under Confidential Officer Review (${slaTag}${geoTag})`
          };
        }
        // Real lifecycle stage progression synced with dataset SLA window (never jumps straight to 100%!)
        const stagePctMap = {
          ASSIGNED: 30,
          ACCEPTED: 45,
          EN_ROUTE: 60,
          ON_SITE: 75,
          WORK_COMPLETED: 88,
          HELD_FRAUD_REVIEW: 28,
          CLUSTER_PENDING_DISPATCH: 32,
          HELD_SENSITIVE_REVIEW: 38,
        };
        const stageLabelMap = {
          ASSIGNED: "Crew Assigned",
          ACCEPTED: "Crew Accepted",
          EN_ROUTE: "Crew En Route",
          ON_SITE: "Crew On Site",
          WORK_COMPLETED: "Work Done — Verifying",
          CLUSTER_PENDING_DISPATCH: "Same-Area Cluster Review",
          HELD_FRAUD_REVIEW: "Verification Review",
        };
        const remHours = dueDt && !Number.isNaN(dueDt.getTime()) ? Math.round((dueDt.getTime() - Date.now()) / 3600000) : slaDays * 24;
        const remDays = Math.max(1, Math.ceil(Math.max(1, remHours) / 24));
        const pct = st === "Submitted" ? 15 : (stagePctMap[woSt] || 30);
        const stageLbl = stageLabelMap[woSt] || (st === "Submitted" ? "Submitted & Queued" : "In Progress");
        if (remHours <= 0) {
          return {
            pct: Math.max(pct, 85),
            cls: "h-full bg-urgent rounded-full transition-all duration-300",
            text: `${stageLbl} • Past ${slaDays}d Dataset SLA (${dueStr || "Overdue"}) — Escalated${geoTag}`
          };
        }
        return {
          pct,
          cls: `h-full rounded-full transition-all duration-300 ${rec.structured_draft?.geo_verified_proof || remHours <= 12 ? "bg-urgent" : "bg-primary"}`,
          text: `${stageLbl}${subStr ? " • Filed " + subStr : ""} • ${slaTag} (${remDays}d left)${geoTag}`
        };
      };
      if (slaTxt && slaBar) {
        const rs = formatResolutionStatus(d);
        slaTxt.textContent = rs.text;
        slaBar.style.width = `${rs.pct}%`;
        slaBar.className = rs.cls;
      }

      const imgVer = d.image_verification || d.structured_draft?.image_verification || null;
      const imgVerBox = document.getElementById("track-image-verify-box");
      const actionsSec = document.getElementById("track-actions-section");
      if (imgVerBox) {
        if (imgVer?.checked && imgVer?.auto_resolved_fake) {
          const sc = Number(imgVer.match_score ?? 0);
          const thr = Number(imgVer.threshold ?? 70);
          const srcLbl = imgVer.geo_tagged ? "Geo-Tagged Photo" : "Attached Photo";
          const newBtnLbl = lang === "mr"
            ? "योग्य फोटोसह नवीन तक्रार नोंदवा"
            : lang === "hi"
            ? "सही फोटो के साथ नई शिकायत दर्ज करें"
            : lang === "hg"
            ? "Sahi Photo Ke Saath Nayi Grievance Banayein"
            : lang === "mg"
            ? "Yogya Photo Sobat Navin Takrar Banva"
            : "Generate New Grievance with Correct Image";
          imgVerBox.className = "p-gutter-md rounded-lg bg-urgent-container border border-urgent/50 text-on-urgent-container flex flex-col gap-3";
          imgVerBox.innerHTML = `
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2">
                <span class="material-symbols-outlined text-[22px] text-urgent shrink-0">gpp_bad</span>
                <span class="font-headline text-title-md">Fake / Unrelated Image Detected — Automatically Resolved</span>
              </div>
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="px-2.5 py-0.5 rounded-full bg-urgent text-white font-mono text-[11px] font-bold">Match: ${sc}% (&lt; ${thr}%)</span>
                <span class="px-2.5 py-0.5 rounded-full bg-surface-card/80 text-on-surface font-mono text-[11px]">${esc(srcLbl)}</span>
              </div>
            </div>
            <div class="text-body-md flex flex-col gap-1">
              <p><strong>Scanned Image Content:</strong> ${esc(imgVer.image_description || imgVer.detected_subject || "Unrelated image")}</p>
              <p><strong>Verification Result:</strong> ${esc(imgVer.comparison_reason || "The uploaded image does not match the grievance you provided.")}</p>
              <p class="font-medium mt-0.5">This grievance has been <strong>automatically resolved</strong> because the photo does not match your complaint. Please generate a new grievance with a genuine image of the actual civic issue.</p>
            </div>
            <div class="flex flex-wrap items-center gap-3 pt-1">
              <a href="/submit" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-primary text-on-primary font-label text-label-lg shadow-sm hover:opacity-95">
                <span class="material-symbols-outlined text-[18px]">add_a_photo</span>
                <span>${esc(newBtnLbl)}</span>
              </a>
            </div>`;
          if (actionsSec) actionsSec.classList.add("hidden");
        } else if (imgVer?.checked && imgVer?.passed) {
          const sc = Number(imgVer.match_score ?? 100);
          const thr = Number(imgVer.threshold ?? 70);
          imgVerBox.className = "p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/35 text-emerald-800 dark:text-emerald-200 flex flex-wrap items-center justify-between gap-2 text-body-md";
          imgVerBox.innerHTML = `
            <div class="flex items-center gap-2">
              <span class="material-symbols-outlined text-[19px] text-emerald-600 dark:text-emerald-400 shrink-0">verified</span>
              <span><strong>Gemini Photo Verified (${sc}% Match ≥ ${thr}%)</strong>${imgVer.geo_tagged ? " • Geo-Tagged" : ""}${imgVer.image_description ? " — " + esc(imgVer.image_description) : ""}</span>
            </div>`;
          if (actionsSec) actionsSec.classList.remove("hidden");
        } else {
          imgVerBox.classList.add("hidden");
          imgVerBox.innerHTML = "";
          if (actionsSec) actionsSec.classList.remove("hidden");
        }
      }

      const clBox = document.getElementById("track-cluster-box");
      const clTxt = document.getElementById("track-cluster-text");
      if (clBox && clTxt) {
        if (d.incident_group?.incident_group_id && !(d.sensitive || d.identity_hiding)) {
          clBox.classList.remove("hidden");
          const clCount = Number(d.incident_group.linked_ticket_count || 2);
          const dupCount = Math.max(1, clCount - 1);
          const locDisp = (d.broad_location_locality && d.broad_location_locality !== "PROTECTED")
            ? `${d.broad_location_locality}, ${d.incident_group.broad_location_taluka}`
            : d.incident_group.broad_location_taluka;
          clTxt.textContent = `Group Update Sync (${d.incident_group.incident_group_id}): Grouped with ${dupCount} similar citizen report${dupCount === 1 ? "" : "s"} (${clCount} total) in ${locDisp}. Field Crew assignment, site photos, SLA & solution updates automatically sync to every citizen in this group while your ticket ${d.grievance_id} stays private.`;
        } else clBox.classList.add("hidden");
      }

      const woBox = document.getElementById("track-work-order-box");
      const woDet = document.getElementById("track-wo-detail");
      const woBadge = document.getElementById("track-wo-badge");
      if (woBox && Array.isArray(d.work_orders) && d.work_orders.length) {
        const latestWo = d.work_orders[0];
        woBox.classList.remove("hidden");
        const woNote = String(latestWo.field_notes || "").replace(/ANON-[A-Z0-9-]+/gi, "Protected").trim();
        if (woDet) woDet.textContent = `${latestWo.work_order_id} • ${workStatusLabel(latestWo.work_status)}${woNote ? " — " + woNote : ""}`;
        if (woBadge) {
          woBadge.textContent = workStatusLabel(latestWo.work_status);
          woBadge.className = `px-3 py-1 rounded-full font-mono text-label-sm ${pillClass(latestWo.work_status)}`;
        }
      } else if (woBox) woBox.classList.add("hidden");

      const cleanCitizenText = (raw) => String(raw || "")
        .replace(/\[RULE_[^\]]+\]\s*/gi, "")
        .replace(/Routine category\s+[A-Z0-9]+\s*\([^)]*\)\s*with confidence[^.]*\./gi, "")
        .replace(/Eligible for automated work-order dispatch[^.]*\./gi, "")
        .replace(/AI-Generated\s*[•:-]*\s*Unverified:\s*/gi, "")
        .replace(/ANON-[A-Z0-9-]+/gi, "Protected")
        .replace(/\s{2,}/g, " ")
        .trim();

      const issueLabel = cleanCitizenText(d.after_image_hint || d.before_image_hint || d.ai_summary) || `${d.subcategory || d.category || "Civic Issue"} — ${d.broad_location_taluka || "Nanded"}`;
      const deptLabel = d.department_name || d.department_id || "Assigned Department";
      const st = String(d.status || "Submitted");
      const actionStepText = (st === "Closed")
        ? (lang === "mr" ? "तक्रार यशस्वीरित्या पूर्ण आणि बंद झाली आहे." : lang === "hi" ? "शिकायत सफलतापूर्वक पूर्ण और बंद हो चुकी है।" : lang === "hg" ? "Aapki complaint resolve hokar close ho chuki hai." : lang === "mg" ? "Tumchi takrar resolve houn close zali aahe." : "Resolved and confirmed closed.")
        : (st === "Resolved")
        ? (lang === "mr" ? "विभागाने काम पूर्ण केले आहे. समाधानी असल्यास पुष्टी करा किंवा नसल्यास पुन्हा उघडा." : lang === "hi" ? "विभाग ने कार्य पूर्ण कर दिया है। संतुष्ट होने पर पुष्टि करें या पुनः खोलें।" : lang === "hg" ? "Department ne kaam complete kar diya hai. Neeche Confirm karein ya issue baki ho toh Dispute karein." : lang === "mg" ? "Vibhagane kaam poorna kele aahe. Samadhani aslyas Confirm kara kinwa adchan aslyas Dispute kara." : "Department marked the repair complete. Please confirm below or reopen if the issue remains.")
        : (st === "Disputed")
        ? (lang === "mr" ? "तुमच्या अभिप्रायानंतर ही तक्रार वरिष्ठ अधिकाऱ्यांकडे पुन्हा तपासासाठी पाठवली आहे." : lang === "hi" ? "आपकी आपत्ति पर इसे वरिष्ठ अधिकारी की पुनः जांच के लिए भेजा गया है।" : lang === "hg" ? "Aapke dispute ke baad case senior officer ko fresh inspection ke liye bheja gaya hai." : lang === "mg" ? "Tumchya dispute nantar case senior officer kade fresh inspection sathi pathavli aahe." : "Reopened based on your feedback and assigned to a senior officer for fresh inspection.")
        : (st === "Policy Held" || d.sensitive || d.identity_hiding)
        ? (lang === "mr" ? "ही संवेदनशील तक्रार गोपनीय ठेवून अधिकृत अधिकाऱ्याकडे तपासणीसाठी पाठवली आहे." : lang === "hi" ? "यह संवेदनशील शिकायत गोपनीय रखकर अधिकृत अधिकारी की जांच हेतु भेजी गई है।" : lang === "hg" ? "Yeh sensitive complaint privacy protection ke saath authorized officer ke review me hai." : lang === "mg" ? "Hi sensitive takrar poorna privacy sobat authorized officer chya review madhe aahe." : "Held with strict privacy protection for direct review by an authorized officer.")
        : (Array.isArray(d.work_orders) && d.work_orders.length)
        ? (lang === "mr" ? `${deptLabel} कडील फील्ड पथकाकडे दुरुस्तीची कामे सोपवली आहेत.` : lang === "hi" ? `${deptLabel} के फील्ड दल को मरम्मत का कार्य सौंप दिया गया है।` : lang === "hg" ? `${deptLabel} ki field crew ko repair work assign kar diya gaya hai.` : lang === "mg" ? `${deptLabel} chya field crew la repair che kaam assign kele aahe.` : `Dispatched to the ${deptLabel} field crew for on-ground action.`)
        : (lang === "mr" ? `${deptLabel} कडे कार्यवाहीसाठी नोंदवली आहे.` : lang === "hi" ? `${deptLabel} के पास कार्रवाई हेतु दर्ज की गई है।` : lang === "hg" ? `${deptLabel} ko action ke liye forward kar diya gaya hai.` : lang === "mg" ? `${deptLabel} kade action sathi forward keli aahe.` : `Routed to ${deptLabel} for action.`);

      setEl("track-ai-badge", imgVer?.auto_resolved_fake ? "Gemini Vision • Auto-Resolved" : (st === "Closed" || st === "Resolved" ? "Resolution Update" : (d.sensitive || d.identity_hiding ? "Confidential Review" : "Citizen Summary")));
      const expEl = document.getElementById("track-ai-explanation");
      if (expEl) {
        const resTxt = cleanCitizenText(d.resolution_text || "");
        expEl.innerHTML = `
          <div class="p-3 rounded-lg bg-surface border border-outline flex flex-col gap-1.5">
            <p class="text-body-md text-on-surface"><strong>${lang === "mr" ? "तक्रार सारांश" : lang === "hi" ? "शिकायत सारांश" : lang === "hg" ? "Complaint Summary" : lang === "mg" ? "Takrar Summary" : "Issue Summary"}:</strong> ${esc(issueLabel)}</p>
            <p class="text-body-md text-on-surface-variant"><strong>${lang === "mr" ? "विभाग व स्थिती" : lang === "hi" ? "विभाग एवं स्थिति" : lang === "hg" ? "Department & Update" : lang === "mg" ? "Vibhag ani Update" : "Department & Action"}:</strong> ${esc(deptLabel)} — ${esc(actionStepText)}</p>
            ${resTxt ? `<p class="text-body-md text-on-surface-variant"><strong>${lang === "mr" ? "अधिकाऱ्याची नोंद" : lang === "hi" ? "अधिकारी टिप्पणी" : lang === "hg" ? "Officer Update" : lang === "mg" ? "Officer Note" : "Resolution Note"}:</strong> ${esc(resTxt)}</p>` : ""}
          </div>`;
      }

      const evGrid = document.getElementById("track-evidence-grid");
      if (evGrid) {
        const atts = Array.isArray(d.attachment_keys) ? d.attachment_keys : [];
        const feList = Array.isArray(d.field_evidence) ? d.field_evidence : [];
        const evSig = JSON.stringify({ atts, feList, priv: Boolean(d.sensitive || d.identity_hiding), lang });
        if (evGrid.dataset.nnEvSig !== evSig) {
          evGrid.dataset.nnEvSig = evSig;
          const feByKey = {};
          feList.forEach((item) => { if (item && item.key) feByKey[item.key] = item; });
          const directFieldLabel = lang === "mr" ? "थेट फील्ड वर्कर कडून" : lang === "hi" ? "सीधे फ़ील्ड वर्कर से" : lang === "hg" ? "Seedhe Field Worker Se" : lang === "mg" ? "Thet Field Worker Kadoon" : "Direct from Field Worker";
          evGrid.innerHTML = atts.length
            ? atts.map((k, i) => {
              const kStr = String(k);
              const fe = feByKey[kStr];
              const isFieldDirect = Boolean(fe) || kStr.startsWith("field_");
              const isAfter = isFieldDirect || kStr.startsWith("after_");
              const photoTitle = isFieldDirect
                ? `${directFieldLabel}${fe?.worker_name ? ` (${fe.worker_name})` : ""}`
                : isAfter
                ? (lang === "mr" ? "दुरुस्तीनंतरचा फोटो" : lang === "hi" ? "मरम्मत के बाद का फोटो" : lang === "hg" ? "Repair Ke Baad Ka Photo" : lang === "mg" ? "Repair Nantar Cha Photo" : "After-Repair Verification Photo")
                : (lang === "mr" ? `नागरिकाने जोडलेला फोटो #${i + 1}` : lang === "hi" ? `नागरिक द्वारा संलग्न फोटो #${i + 1}` : lang === "hg" ? `Attached Photo #${i + 1}` : lang === "mg" ? `Jodlela Photo #${i + 1}` : `Citizen Evidence Photo #${i + 1}`);
              const badgeCls = isFieldDirect
                ? "inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-700 dark:text-emerald-300 text-label-sm font-label w-fit"
                : "text-label-sm font-label text-on-surface-variant";
              const noteHtml = fe?.notes
                ? `<p class="text-[11px] text-on-surface-variant mt-0.5">${esc(fe.notes)}</p>`
                : "";
              return `<div class="flex flex-col gap-1.5"><span class="${badgeCls}">${esc(photoTitle)}</span>${renderEvidenceMediaHtml(k, photoTitle)}${noteHtml}</div>`;
            }).join("")
            : `<p class="col-span-full text-label-sm text-on-surface-variant">${(d.sensitive || d.identity_hiding) ? "Protected case attachments are accessible only to the authorized reviewing officer." : "No photos uploaded for this complaint yet."}</p>`;
          hydrateGeoTagBadges(evGrid);
        }
      }

      const notifBox = document.getElementById("track-notif-list");
      if (notifBox) {
        const notifs = Array.isArray(d.notifications) ? d.notifications : [];
        notifBox.innerHTML = notifs.length
          ? notifs.map((n) => `<div class="p-3 rounded-md bg-surface border border-outline flex flex-col gap-1"><div class="flex items-center justify-between text-label-sm font-label"><span>${esc(n.channel)}</span><span class="font-mono text-on-surface-variant">${esc((n.sent_at || "").slice(0, 16).replace("T", " "))}</span></div><p class="text-body-md">${esc(cleanCitizenText(n.message_preview || n.subject))}</p></div>`).join("")
          : `<p class="text-label-sm text-on-surface-variant">No notification updates recorded yet.</p>`;
      }
      if (getLang() !== "en") translateAllDom(getLang());
    };

    try {
      const ticket = await api(`/api/grievances/${encodeURIComponent(gid)}`);
      if (ticket?.grievance_id) {
        localStorage.setItem(STORAGE_ACTIVE_GID, ticket.grievance_id);
        propagateTicketLinks(ticket.grievance_id);
      }
      render(ticket);
      if (window._nnTrackStream) {
        try { window._nnTrackStream.close(); } catch {}
        window._nnTrackStream = null;
      }
      if (window.EventSource && ticket.status !== "Closed") {
        const trackGid = ticket.grievance_id || gid;
        const es = new EventSource(`/api/grievances/${encodeURIComponent(trackGid)}/stream`);
        window._nnTrackStream = es;
        let refreshTimer = null;
        const refreshTicket = (ev) => {
          // Ignore initial snapshot/done frames emitted right after connect (ticket was just fetched)
          const evId = String(ev?.lastEventId || "");
          if (evId.startsWith("snap-") || evId.startsWith("done-")) return;
          clearTimeout(refreshTimer);
          refreshTimer = setTimeout(() => {
            api(`/api/grievances/${encodeURIComponent(trackGid)}`).then((fresh) => {
              render(fresh);
              if (fresh?.status === "Closed") {
                try { es.close(); } catch {}
              }
            }).catch(() => {});
          }, 250);
        };
        es.addEventListener("update", refreshTicket);
        es.addEventListener("completed", refreshTicket);
        es.addEventListener("milestone", refreshTicket);
        window.addEventListener("pagehide", () => { try { es.close(); } catch {} }, { once: true });
      }
    } catch (err) {
      localStorage.removeItem(STORAGE_ACTIVE_GID);
      toast(err.message, "warn");
      const ttl = document.getElementById("track-title");
      const dpt = document.getElementById("track-dept");
      const evGrid = document.getElementById("track-evidence-grid");
      const notifBox = document.getElementById("track-notif-list");
      const expEl = document.getElementById("track-ai-explanation");
      const blocked = /authorized|sign in/i.test(String(err.message || ""));
      if (ttl) ttl.textContent = blocked ? `Private Ticket — ${gid}` : `Ticket ${gid} not found`;
      if (dpt) dpt.textContent = blocked
        ? "Only the citizen who filed this ticket or an authorized officer can inspect or modify it."
        : "Please double-check your created Track ID (e.g. GRV-00801) and try again.";
      if (expEl && blocked) expEl.textContent = "Access restricted for citizen privacy protection.";
      if (evGrid && blocked) evGrid.innerHTML = "";
      if (notifBox && blocked) notifBox.innerHTML = "";
    }
  }

  async function initDispute() {
    let gid = activeGrievanceId(false);
    if (!gid) {
      try {
        const mine = await fetch("/api/v1/citizen/grievances", { credentials: "same-origin", cache: "no-store" }).then((r) => (r.ok ? r.json() : null));
        gid = normalizeTicketInput(mine?.items?.[0]?.grievance_id || "");
      } catch {}
    }
    if (gid) propagateTicketLinks(gid);
    const b1 = document.getElementById("dispute-gid-badge"); if (b1) b1.textContent = gid || "—";
    const b2 = document.getElementById("dispute-gid-inline"); if (b2) b2.textContent = gid || "—";
    const dBtn = document.getElementById("dispute-submit-btn");
    if (gid) {
      try {
        await api(`/api/grievances/${encodeURIComponent(gid)}`);
      } catch (err) {
        localStorage.removeItem(STORAGE_ACTIVE_GID);
        toast(err.message, "warn");
        if (dBtn) dBtn.disabled = true;
      }
    }
    dBtn?.addEventListener("click", async () => {
      if (!gid) return toast("Open one of your own grievances first.", "warn");
      const r = qs('input[name="reason"]:checked')?.parentElement?.textContent.trim() || "Unresolved";
      const notes = (document.getElementById("dispute-notes") || qs("main textarea"))?.value.trim() || "";
      try {
        await api(`/api/v1/grievances/${encodeURIComponent(gid)}/dispute`, { method: "POST", body: JSON.stringify({ reason: notes ? `${r}: ${notes}` : r }) });
        location.href = `/track/${encodeURIComponent(gid)}`;
      } catch (err) { toast(err.message, "error"); }
    });
  }

  async function initRate() {
    let gid = activeGrievanceId(false);
    if (!gid) {
      try {
        const mine = await fetch("/api/v1/citizen/grievances", { credentials: "same-origin", cache: "no-store" }).then((r) => (r.ok ? r.json() : null));
        const items = Array.isArray(mine?.items) ? mine.items : [];
        const pick = items.find((x) => x.status === "Resolved") || items[0];
        gid = normalizeTicketInput(pick?.grievance_id || "");
      } catch {}
    }
    if (gid) propagateTicketLinks(gid);
    const b = document.getElementById("rate-gid-badge"); if (b) b.textContent = gid || "—";
    const subBtn = document.getElementById("rate-submit-btn") || qs("main button.bg-primary");
    if (gid) {
      try {
        await api(`/api/grievances/${encodeURIComponent(gid)}`);
      } catch (err) {
        localStorage.removeItem(STORAGE_ACTIVE_GID);
        toast(err.message, "warn");
        if (subBtn) subBtn.disabled = true;
      }
    }
    let rating = 5;
    qsa(".star-btn").forEach((btn) => btn.addEventListener("click", () => { rating = Number(btn.dataset.star) || 5; }));
    subBtn?.addEventListener("click", async () => {
      if (!gid) return toast("Select one of your own grievances first.", "warn");
      try {
        subBtn.disabled = true;
        const fb = (document.getElementById("rate-feedback") || qs("main textarea"))?.value.trim() || "";
        await api(`/api/v1/grievances/${encodeURIComponent(gid)}/confirm`, { method: "POST", body: JSON.stringify({ rating, feedback: fb }) });
        toast("Feedback submitted — thank you!", "success");
        location.href = "/home";
      } catch (err) {
        subBtn.disabled = false;
        toast(err.message, "error");
      }
    });
  }

  async function initCitizenGrievances() {
    const sec = document.getElementById("citizen-grievances-list") || qs("main section");
    if (!sec) return;
    let statusTab = window._nnCitizenGrievancesTab || "all";
    let lastFingerprint = "";
    let loadingInFlight = false;

    if (Array.isArray(window._nnCitizenGrievanceStreams)) {
      window._nnCitizenGrievanceStreams.forEach((es) => { try { es.close(); } catch {} });
      window._nnCitizenGrievanceStreams = [];
    }
    if (window._nnCitizenGrievancePoll) {
      clearInterval(window._nnCitizenGrievancePoll);
      window._nnCitizenGrievancePoll = null;
    }

    const filterMeta = [
      { id: "filter-all", label: "All", val: "all" },
      { id: "filter-active", label: "Active", val: "active" },
      { id: "filter-draft", label: "Drafts", val: "draft" },
      { id: "filter-closed", label: "Resolved", val: "closed" },
    ];

    function syncFilterStyles() {
      filterMeta.forEach(({ id, val }) => {
        const el = document.getElementById(id);
        if (!el) return;
        const active = statusTab === val;
        el.className = active
          ? "px-3.5 py-1.5 rounded-full bg-surface-card text-on-surface font-label text-label-sm shadow-sm"
          : "px-3.5 py-1.5 rounded-full text-on-surface-variant font-label text-label-sm hover:text-on-surface";
        el.setAttribute("aria-pressed", active ? "true" : "false");
      });
    }

    function applyMyGrievanceFilters() {
      window._nnCitizenGrievancesTab = statusTab;
      syncFilterStyles();
      qsa(".ticket-item", sec).forEach((card) => {
        const matchTab = statusTab === "all" || card.dataset.status === statusTab;
        card.hidden = !matchTab;
      });
    }

    filterMeta.forEach(({ id, val }) => {
      const el = document.getElementById(id);
      if (el && el.dataset.nnBound !== "1") {
        el.dataset.nnBound = "1";
        el.addEventListener("click", () => {
          statusTab = val;
          applyMyGrievanceFilters();
        });
      }
    });

    async function loadGrievances(isBackground = false) {
      if (loadingInFlight) return;
      loadingInFlight = true;
      try {
        const lang = getLang();
        const directFieldBadge = lang === "mr" ? "थेट फील्ड वर्कर कडून" : lang === "hi" ? "सीधे फ़ील्ड वर्कर से" : lang === "hg" ? "Seedhe Field Worker Se" : lang === "mg" ? "Thet Field Worker Kadoon" : "Direct from Field Worker";
        const data = await api("/api/v1/citizen/grievances", { cache: "no-store" });
        const items = Array.isArray(data.items) ? data.items : [];
        const drafts = Array.isArray(data.drafts) ? data.drafts : [];
        const geoMap = (data.media_geo_map && typeof data.media_geo_map === "object") ? data.media_geo_map : {};
        const availableSet = Array.isArray(data.available_media_keys) ? new Set(data.available_media_keys) : null;

        // Compute lightweight fingerprint so background refresh NEVER tears down loaded images/videos when nothing changed
        const fp = JSON.stringify({
          lang,
          items: items.map((t) => [
            t.grievance_id,
            t.status,
            t.latest_work_status || t.structured_draft?.work_status || "",
            t.priority || "",
            t.sla_days || 5,
            t.sla_due_at || "",
            (t.attachment_keys || []).join(","),
            (t.field_evidence || []).map((x) => x?.key || "").join(","),
          ]),
          drafts: drafts.map((d) => [d.draft_id || "", d.updated_at || "", d.summary || ""]),
        });
        if (isBackground && fp === lastFingerprint) {
          return;
        }
        lastFingerprint = fp;

        let activeC = 0, closedC = 0;
        const parts = [];
        items.forEach((t) => {
          const tal = t.broad_location_taluka || "Nanded";
          const ward = t.broad_location_locality && t.broad_location_locality !== "PROTECTED" ? t.broad_location_locality : "";
          const closed = ["Resolved", "Closed"].includes(t.status);
          if (closed) { closedC += 1; } else { activeC += 1; }

          const feList = Array.isArray(t.field_evidence) ? t.field_evidence : [];
          const feMap = {};
          feList.forEach((item) => { if (item && item.key) feMap[item.key] = item; });
          const allAtts = Array.isArray(t.attachment_keys) ? t.attachment_keys : [];
          const citizenKeys = [];
          const fieldKeys = [];
          allAtts.forEach((k) => {
            const ks = String(k);
            if (feMap[ks] || ks.startsWith("field_") || ks.startsWith("after_")) {
              if (!fieldKeys.includes(ks)) fieldKeys.push(ks);
            } else if (!citizenKeys.includes(ks)) {
              citizenKeys.push(ks);
            }
          });
          feList.forEach((item) => {
            if (item?.key && !fieldKeys.includes(item.key)) fieldKeys.push(item.key);
          });
          const firstWorker = feList.find((x) => x?.worker_name)?.worker_name || "";
          const citizenMediaLabel = lang === "mr" ? "तुमचे अपलोड केलेले फोटो / व्हिडिओ" : lang === "hi" ? "आपके अपलोड किए गए फ़ोटो / वीडियो" : lang === "hg" ? "Aapke Uploaded Photos / Videos" : lang === "mg" ? "Tumche Uploaded Photos / Videos" : "Your Uploaded Photos / Videos";
          const mediaOpts = { preload: "none", geoMap, availableSet };
          const citizenPhotosHtml = citizenKeys.length
            ? `<div class="mt-2.5 pt-2.5 border-t border-outline/70 flex flex-col gap-2">
                 <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-primary-container border border-primary/30 text-on-primary-container text-label-sm font-label w-fit">
                   <span class="material-symbols-outlined text-[14px]">photo_library</span>
                   <span>${esc(citizenMediaLabel)}</span>
                 </div>
                 <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">${citizenKeys.slice(0, 4).map((ck) => `<div class="flex flex-col gap-1">${renderEvidenceMediaHtml(ck, citizenMediaLabel, "w-full h-24 object-cover rounded-lg border border-outline", mediaOpts)}</div>`).join("")}</div>
               </div>`
            : "";
          const fieldPhotosHtml = fieldKeys.length
            ? `<div class="mt-2.5 pt-2.5 border-t border-outline/70 flex flex-col gap-2">
                 <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-700 dark:text-emerald-300 text-label-sm font-label w-fit">
                   <span class="material-symbols-outlined text-[14px]">engineering</span>
                   <span>${esc(directFieldBadge)}${firstWorker ? ` (${esc(firstWorker)})` : ""}</span>
                 </div>
                 <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">${fieldKeys.slice(0, 4).map((fk) => `<div class="flex flex-col gap-1">${renderEvidenceMediaHtml(fk, directFieldBadge, "w-full h-24 object-cover rounded-lg border border-outline", mediaOpts)}</div>`).join("")}</div>
               </div>`
            : "";

          const slaDays = Math.max(1, Number(t.sla_days || 5));
          const subDt = t.submission_date ? new Date(t.submission_date) : null;
          const dueDt = t.sla_due_at ? new Date(t.sla_due_at) : (subDt ? new Date(subDt.getTime() + slaDays * 86400000) : null);
          const dueStr = dueDt && !Number.isNaN(dueDt.getTime()) ? dueDt.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "";
          const woSt = String(t.latest_work_status || t.structured_draft?.work_status || "").toUpperCase();
          const cardPct = t.status === "Closed" ? 100
            : t.status === "Resolved" ? 92
            : t.status === "Disputed" ? 55
            : t.status === "Policy Held" ? 38
            : woSt === "WORK_COMPLETED" ? 88
            : woSt === "ON_SITE" ? 75
            : woSt === "EN_ROUTE" ? 60
            : woSt === "ACCEPTED" ? 45
            : t.status === "In Progress" ? 30 : 15;
          const isGeoCritical = Boolean(t.structured_draft?.geo_verified_proof);
          const imgVerCard = t.image_verification || t.structured_draft?.image_verification || null;
          const isFakeAutoResolved = Boolean(imgVerCard?.checked && imgVerCard?.auto_resolved_fake);
          const isPhotoVerified = Boolean(imgVerCard?.checked && imgVerCard?.passed);
          const prioBadge = isFakeAutoResolved
            ? `<span class="px-2 py-0.5 rounded-full bg-urgent text-white font-label text-[11px] font-bold">FAKE / UNRELATED IMAGE (${Number(imgVerCard.match_score ?? 0)}%) • AUTO-RESOLVED</span>`
            : isGeoCritical
            ? `<span class="px-2 py-0.5 rounded-full bg-urgent-container text-on-urgent-container font-label text-[11px] font-bold">GEO-TAGGED • CRITICAL</span>`
            : (String(t.priority || "").toUpperCase() === "CRITICAL" ? `<span class="px-2 py-0.5 rounded-full bg-urgent-container text-on-urgent-container font-label text-[11px] font-bold">CRITICAL</span>` : "");
          const verifiedPhotoChip = isPhotoVerified
            ? `<span class="px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-700 dark:text-emerald-300 font-label text-[11px] font-semibold">Photo Verified • ${Number(imgVerCard.match_score ?? 100)}%</span>`
            : "";
          const fakeNoticeHtml = isFakeAutoResolved
            ? `<div class="mt-2 p-2.5 rounded-lg bg-urgent-container border border-urgent/40 text-on-urgent-container text-[12px] flex flex-wrap items-center justify-between gap-2"><span><strong>Unrelated / Fake Image (${Number(imgVerCard.match_score ?? 0)}% &lt; 70%):</strong> ${esc(imgVerCard.comparison_reason || "Photo did not match grievance. Automatically resolved — please file a new grievance with a correct image.")}</span><a href="/submit" class="px-3 py-1 rounded-md bg-primary text-on-primary font-label text-[11px] shrink-0">Generate New Grievance</a></div>`
            : "";
          const barColor = isFakeAutoResolved ? "bg-urgent" : (t.status === "Closed" || t.status === "Resolved" ? "bg-success" : (t.status === "Disputed" || isGeoCritical ? "bg-urgent" : (t.status === "Policy Held" ? "bg-warning" : "bg-primary")));
          const displayPct = isFakeAutoResolved ? 100 : cardPct;
          const timelineLabel = isFakeAutoResolved
            ? `Auto-Resolved • Fake / Unrelated Image (${Number(imgVerCard.match_score ?? 0)}% < 70%)`
            : `Timeline: ${t.status}${woSt && t.status === "In Progress" ? " (" + workStatusLabel(woSt) + ")" : ""} • ${slaDays}d Dataset SLA`;
          const timelineBarHtml = `<div class="mt-2 flex flex-col gap-1 max-w-xl">
            <div class="flex items-center justify-between text-[11.5px] text-on-surface-variant font-label">
              <span>${esc(timelineLabel)}</span>
              <span class="font-mono">${isFakeAutoResolved ? "100%" : ((dueStr ? "Due " + esc(dueStr) : "") + " (" + displayPct + "%)")}</span>
            </div>
            <div class="w-full h-2 rounded-full bg-surface-container-high overflow-hidden"><div class="h-full ${barColor} rounded-full transition-all duration-300" style="width:${displayPct}%"></div></div>
          </div>`;

          const cardMapBtn = window.NewNivaranLeaflet?.renderMapIconButton
            ? window.NewNivaranLeaflet.renderMapIconButton(
                {
                  ...(t.map_location || {}),
                  taluka: tal,
                  locality: ward,
                  grievanceId: t.grievance_id,
                  subtitle: t.subcategory || t.category || "",
                  status: t.status,
                  priority: t.priority
                },
                { label: "Map", compact: true }
              )
            : "";

          const waSourcePill = (t.source_channel === "whatsapp_twilio" || t.structured_draft?.channel === "whatsapp_twilio")
            ? `<span class="px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/40 text-emerald-700 dark:text-emerald-300 font-label text-[11px] font-semibold">WhatsApp Bot</span>`
            : "";
          parts.push(`<article data-status="${closed ? "closed" : "active"}" data-taluka="${esc(tal)}" data-ward="${esc(ward)}" class="ticket-item bg-surface-card border border-outline rounded-lg p-gutter-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div class="flex flex-col gap-1 flex-1 min-w-0"><div class="flex flex-wrap items-center gap-2"><span class="font-mono text-title-md">${esc(t.grievance_id)}</span><span class="px-2.5 py-0.5 rounded-full font-label text-label-sm ${pillClass(t.status)}">${esc(t.status)}</span>${waSourcePill}${prioBadge}${verifiedPhotoChip}</div>
            <h2 class="font-title text-title-md">${esc(t.subcategory || t.category || t.complaint_text)}</h2><p class="text-label-sm text-on-surface-variant">Dept ${esc(t.department_id || "TBD")}${t.department_name ? " • " + esc(t.department_name) : ""} • ${esc(tal)}${ward ? " • " + esc(ward) : ""}</p>${timelineBarHtml}${fakeNoticeHtml}${citizenPhotosHtml}${fieldPhotosHtml}</div>
            <div class="flex flex-wrap items-center gap-2 shrink-0 self-start md:self-center">${cardMapBtn}<a href="/track/${encodeURIComponent(t.grievance_id)}" class="px-4 py-2.5 rounded-md bg-primary text-on-primary font-label text-label-lg">Track Live</a></div></article>`);
        });
        drafts.forEach((d, idx) => {
          const dTal = d.taluka || "Nanded";
          const dWard = d.locality || "";
          const cleanSum = String(d.summary || d.complaint_text || "").replace(/^AI-Generated\s*[•:-]*\s*Unverified:\s*/i, "").trim();
          parts.push(`<article data-status="draft" data-taluka="${esc(dTal)}" data-ward="${esc(dWard)}" class="ticket-item bg-surface-card border border-outline-strong rounded-lg p-gutter-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div class="flex flex-col gap-1"><div class="flex flex-wrap items-center gap-2"><span class="px-2 py-0.5 rounded-full bg-warning-container text-on-warning-container font-mono text-label-sm">Draft (Not Submitted)</span><span class="text-label-sm text-on-surface-variant">${esc(dTal)}${dWard ? " • " + esc(dWard) : ""}</span></div><p class="font-title text-title-md">${esc(cleanSum)}</p></div>
            <div class="flex items-center gap-2 shrink-0"><button type="button" data-resume-idx="${idx}" class="px-4 py-2.5 rounded-md bg-primary text-on-primary font-label text-label-lg">Resume Draft</button><button type="button" data-del-draft="${esc(d.draft_id || "")}" class="px-3 py-2.5 rounded-md border border-outline-strong text-on-surface-variant hover:text-urgent font-label text-label-sm">Delete</button></div></article>`);
        });

        const counts = { all: items.length + drafts.length, active: activeC, draft: drafts.length, closed: closedC };
        filterMeta.forEach(({ id, label, val }) => {
          const el = document.getElementById(id);
          if (el) el.textContent = `${label} (${counts[val] || 0})`;
        });

        sec.innerHTML = parts.length ? parts.join("") : `<div class="nn-illustrated-empty p-6 rounded-xl bg-surface-card border border-outline flex flex-col items-center text-center gap-3 text-body-md text-on-surface-variant"><img src="/static/icons/magnifier_search_bug.svg?v=20261227a" alt="No grievances yet" class="w-36 h-36 object-contain pointer-events-none select-none"/><span>No grievances filed under this encrypted account yet.</span><a href="/submit" class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-primary text-on-primary font-label text-label-md"><span class="material-symbols-outlined text-[16px]" aria-hidden="true">add</span><span>Submit your first complaint</span></a></div>`;
        applyMyGrievanceFilters();

        qsa("[data-resume-idx]", sec).forEach((b) => b.addEventListener("click", () => {
          const d = drafts[Number(b.dataset.resumeIdx)];
          if (!d) return;
          const atts = Array.isArray(d.attachment_keys) ? d.attachment_keys.map((k) => ({ key: k, url: "/uploads/" + k, previewUrl: "/uploads/" + k, name: k, mediaType: isVideoKey(k) ? "video" : "image", sizeKb: 0 })) : [];
          sessionStorage.setItem("nn_active_draft_id", d.draft_id || "");
          sessionStorage.setItem("nn_voice_transcript", JSON.stringify({
            draft_id: d.draft_id || "",
            text: d.complaint_text || "",
            summary: String(d.summary || "").replace(/^AI-Generated\s*[•:-]*\s*Unverified:\s*/i, "").trim(),
            category_id: d.category_id || "",
            taluka: d.taluka || "Nanded",
            locality: d.locality || "",
            attachments: atts
          }));
          location.href = "/submit";
        }));
        qsa("[data-del-draft]", sec).forEach((b) => b.addEventListener("click", async () => {
          const did = b.dataset.delDraft;
          if (!did) return;
          try {
            await api(`/api/v1/citizen/drafts/${encodeURIComponent(did)}`, { method: "DELETE" });
            toast("Draft deleted.", "success");
            lastFingerprint = "";
            loadGrievances(false);
          } catch (err) { toast(err.message, "error"); }
        }));
      } catch (err) {
        if (isBackground) return;
        const msg = String(err?.message || "");
        if (/401|sign in|auth|unauthorized/i.test(msg)) {
          sec.innerHTML = `<div class="p-6 rounded-lg bg-surface-card border border-outline flex flex-wrap items-center justify-between gap-4"><div><h2 class="font-title text-title-md">Sign In Required for Personal Grievances</h2><p class="text-body-md text-on-surface-variant">Citizen personal data and drafts are encrypted at rest and hidden from public access.</p></div><a href="/citizen/auth?next=%2Fcitizen%2Fgrievances" class="px-5 py-2.5 rounded-md bg-primary text-on-primary font-label text-label-lg">Citizen Sign In</a></div>`;
        } else {
          sec.innerHTML = `<div class="p-6 rounded-lg bg-surface-card border border-outline flex flex-wrap items-center justify-between gap-4"><div><h2 class="font-title text-title-md">Could not load grievances right now</h2><p class="text-body-md text-on-surface-variant">${esc(msg || "Temporary connection issue — please retry.")}</p></div><button id="nn-retry-grievances" type="button" class="px-5 py-2.5 rounded-md bg-primary text-on-primary font-label text-label-lg">Retry Now</button></div>`;
          document.getElementById("nn-retry-grievances")?.addEventListener("click", () => {
            lastFingerprint = "";
            loadGrievances(false);
          });
        }
      } finally {
        loadingInFlight = false;
      }
    }

    await loadGrievances(false);
    // Single lightweight visibility-aware background sync (zero SSE connection starvation, zero media re-buffering)
    window._nnCitizenGrievancePoll = setInterval(() => {
      if (document.visibilityState === "visible") {
        loadGrievances(true);
      }
    }, 15000);
    window.addEventListener("pagehide", () => {
      if (window._nnCitizenGrievancePoll) {
        clearInterval(window._nnCitizenGrievancePoll);
        window._nnCitizenGrievancePoll = null;
      }
    }, { once: true });
  }

  window.filterDepts = function () {
    const q = (document.getElementById("dept-search")?.value || "").trim().toLowerCase();
    qsa("#transparency-dept-grid .dept-card, .dept-card").forEach((card) => {
      const txt = (card.textContent || "").toLowerCase();
      card.style.display = (!q || txt.includes(q)) ? "" : "none";
    });
  };

  async function initTransparency() {
    const grid = document.getElementById("transparency-dept-grid") || qs("main section.grid:last-of-type") || qs("main section.grid");
    const sumBox = document.getElementById("transparency-live-summary");
    if (!grid) return;
    try {
      const [depts, stats, cats] = await Promise.all([
        api("/api/departments"),
        api("/api/v1/public/stats"),
        api("/api/categories"),
      ]);
      const bd = stats.live_department_breakdown || {};
      const histBd = stats.department_breakdown || {};
      const dsSum = stats.dataset_summary || {};
      const actors = dsSum.resolution_actors || {};
      const fb = dsSum.citizen_feedback || {};

      const liveTotal = Number(stats.live_total_count ?? 0);
      const liveOpen = Number(stats.live_open_count ?? 0);
      const liveResolved = Number(stats.live_resolved_count ?? 0);
      const liveProt = Number(stats.live_sensitive_protected_count ?? 0);

      const histTotal = Number(dsSum.synthetic_history_records ?? stats.total_history ?? 800);
      const histResolved = Number(dsSum.synthetic_resolved_records ?? 496);
      const histOpen = Number(dsSum.synthetic_open_records ?? Math.max(0, histTotal - histResolved));

      const combinedTotal = liveTotal + histTotal;
      const combinedResolved = liveResolved + histResolved;
      const combinedOpen = liveOpen + histOpen;
      const combinedPct = combinedTotal > 0 ? Math.round((combinedResolved / combinedTotal) * 100) : 0;

      const allCats = cats.items || [];
      const sensRulesCount = allCats.filter((c) => c.sensitive).length;
      const catCountsByDept = {};
      allCats.forEach((c) => {
        catCountsByDept[c.responsible_department_id] = (catCountsByDept[c.responsible_department_id] || 0) + 1;
      });

      if (sumBox) {
        sumBox.innerHTML = `
          <div class="bg-surface-card border border-outline rounded-xl p-4"><span class="text-label-sm text-on-surface-variant block">Unified Departments &amp; Rules</span><span class="font-headline text-headline-md">${esc(stats.total_departments || 20)} Depts</span><span class="text-label-sm text-on-surface-variant block">${esc(allCats.length || 30)} Categories (${esc(sensRulesCount)} Sensitive)</span></div>
          <div class="bg-surface-card border border-outline rounded-xl p-4"><span class="text-label-sm text-on-surface-variant block">Combined Cases (Live + Dataset)</span><span class="font-headline text-headline-md">${combinedTotal}</span><span class="text-label-sm text-on-surface-variant block">${liveTotal} Live User • ${histTotal} Dataset Archive</span></div>
          <div class="bg-surface-card border border-outline rounded-xl p-4"><span class="text-label-sm text-on-surface-variant block">Automated Resolution Rate</span><span class="font-headline text-headline-md">${combinedPct}% Solved</span><span class="text-label-sm text-on-surface-variant block">${combinedResolved} Solved • ${combinedOpen} Active/Open</span></div>
          <div class="bg-surface-card border border-outline rounded-xl p-4"><span class="text-label-sm text-on-surface-variant block">Human Guard &amp; Satisfaction</span><span class="font-headline text-headline-md">${esc(actors.HUMAN_OFFICER || 403)} Human / ${esc(liveProt)} Guarded</span><span class="text-label-sm text-on-surface-variant block">Satisfied: ${esc(fb.Satisfied || 101)} • Partial: ${esc(fb["Partially satisfied"] || 146)}</span></div>`;
      }

      grid.innerHTML = (depts.items || []).map((d) => {
        const st = bd[d.department_id] || { total: 0, resolved: 0, open: 0 };
        const hst = histBd[d.department_id] || { total: 0, resolved: 0, open: 0 };
        const sens = ["D010", "D016", "D017", "D018", "D020"].includes(d.department_id);
        const lTot = Number(st.total || 0);
        const lRes = Number(st.resolved || 0);
        const hTot = Number(hst.total || 0);
        const hRes = Number(hst.resolved || 0);
        const cTot = lTot + hTot;
        const cRes = lRes + hRes;
        const pct = cTot > 0 ? Math.round((cRes / cTot) * 100) : 0;
        const ruleCnt = catCountsByDept[d.department_id] || 0;
        return `<article class="dept-card bg-surface-card border ${sens ? "border-urgent" : "border-outline"} rounded-xl p-gutter-lg flex flex-col gap-2.5" data-dept-id="${esc(d.department_id)}">
          <div class="flex justify-between items-center gap-2"><span class="font-mono text-label-sm px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container">${esc(d.department_id)} • ${ruleCnt} Rules</span><span class="font-mono text-label-sm text-on-success-container">${pct}% Solved (${esc(cRes)}/${esc(cTot)})</span></div>
          <h2 class="font-title text-title-md">${esc(d.department_name)}</h2>
          <p class="text-body-md text-on-surface-variant">${esc(d.service_scope || "")}</p>
          <div class="grid grid-cols-2 gap-2 text-label-sm font-mono bg-surface rounded-lg p-2 border border-outline">
            <span>Live: ${esc(lTot)} (${esc(lRes)} done)</span>
            <span>Dataset: ${esc(hTot)} (${esc(hRes)} done)</span>
          </div>
          <div class="w-full h-1.5 rounded-full bg-surface-variant overflow-hidden"><div class="h-full bg-primary rounded-full transition-all duration-300" style="width:${pct}%"></div></div>
          <a href="/submit?dept=${encodeURIComponent(d.department_id)}" class="text-label-lg font-label text-primary hover:underline mt-auto">Report ${esc(d.department_id)} Issue →</a></article>`;
      }).join("");

      const catBox = document.getElementById("transparency-category-master");
      if (catBox) {
        catBox.innerHTML = allCats.map((c) => `
          <div class="cat-rule-card p-3 rounded-xl bg-surface border ${c.sensitive ? "border-urgent" : "border-outline"} flex flex-col gap-1" data-cat-search="${esc((c.category_id + " " + c.subcategory + " " + c.responsible_department + " " + c.responsible_department_id).toLowerCase())}">
            <div class="flex items-center justify-between gap-2">
              <span class="font-mono text-label-sm px-2 py-0.5 rounded bg-primary-container text-on-primary-container">${esc(c.category_id)} • SLA ${esc(c.sla_days)}d</span>
              <span class="text-[11px] font-bold px-2 py-0.5 rounded-full ${c.sensitive ? "bg-urgent-container text-on-urgent-container" : "bg-success-container text-on-success-container"}">${c.sensitive ? "SENSITIVE • HUMAN ONLY" : "AUTO-ELIGIBLE"}</span>
            </div>
            <span class="font-title text-label-lg text-on-surface">${esc(c.subcategory)}</span>
            <span class="text-label-sm text-on-surface-variant">${esc(c.responsible_department)} (${esc(c.responsible_department_id)}) • Priority: ${esc(c.default_priority)}</span>
          </div>`).join("");
      }

      const tSel = document.getElementById("hist-filter-taluka");
      const dSel = document.getElementById("hist-filter-dept");
      const qIn = document.getElementById("hist-filter-q");
      const hBtn = document.getElementById("hist-filter-btn");
      const hList = document.getElementById("transparency-history-list");
      const topSearch = document.getElementById("dept-search");
      if (tSel && tSel.options.length <= 1) {
        Object.keys(stats.taluka_breakdown || {}).sort().forEach((t) => tSel.add(new Option(t, t)));
      }
      if (dSel && dSel.options.length <= 1) {
        (depts.items || []).forEach((d) => dSel.add(new Option(`${d.department_id} — ${d.department_name}`, d.department_id)));
      }
      const loadHistory = async () => {
        if (!hList) return;
        const params = new URLSearchParams({ limit: "12" });
        if (tSel?.value) params.set("taluka", tSel.value);
        if (dSel?.value) params.set("department_id", dSel.value);
        const effQ = qIn?.value?.trim() || topSearch?.value?.trim() || "";
        if (effQ) params.set("q", effQ);
        const res = await api(`/api/grievances/history?${params.toString()}`);
        hList.innerHTML = (res.items || []).map((g) => `
          <article class="p-3.5 rounded-xl bg-surface border border-outline flex flex-col gap-1.5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="font-mono text-label-sm font-bold text-primary">${esc(g.grievance_id)} • ${esc(g.category_id || "")}</span>
              <span class="px-2 py-0.5 rounded-full text-[11px] font-mono ${pillClass(g.status)}">${esc(g.status)}</span>
            </div>
            <p class="text-body-md text-on-surface line-clamp-2">${esc(g.complaint_text || "")}</p>
            <div class="flex flex-wrap items-center justify-between gap-2 text-label-sm text-on-surface-variant font-mono">
              <span>${esc(g.broad_location_taluka || "Nanded")}${g.broad_location_locality && g.broad_location_locality !== "PROTECTED" ? " • " + esc(g.broad_location_locality) : ""}</span>
              <span>SLA ${esc(g.sla_days || 5)}d • Actor: ${esc(g.resolution_actor || "NOT_RESOLVED")}</span>
            </div>
          </article>`).join("") || `<div class="col-span-full p-6 rounded-xl bg-surface border border-outline flex flex-col items-center gap-2 text-on-surface-variant"><img src="/static/icons/magnifier_search_bug.svg?v=20261227a" class="w-24 h-24 object-contain" alt="No records match"/><span>No matching archive records found.</span></div>`;
      };
      if (topSearch) {
        let syncTimer = null;
        window.filterDepts = () => {
          const q = (topSearch.value || "").trim().toLowerCase();
          qsa(".dept-card", grid).forEach((card) => {
            card.classList.toggle("hidden", Boolean(q) && !card.textContent.toLowerCase().includes(q));
          });
          if (catBox) {
            qsa(".cat-rule-card", catBox).forEach((card) => {
              card.classList.toggle("hidden", Boolean(q) && !card.textContent.toLowerCase().includes(q));
            });
          }
          clearTimeout(syncTimer);
          syncTimer = setTimeout(loadHistory, 260);
        };
      }
      if (hList) {
        hBtn?.addEventListener("click", loadHistory);
        tSel?.addEventListener("change", loadHistory);
        dSel?.addEventListener("change", loadHistory);
        qIn?.addEventListener("keydown", (e) => { if (e.key === "Enter") loadHistory(); });
        loadHistory();
      }
    } catch {
      grid.innerHTML = `<div class="col-span-full p-6 rounded-lg bg-surface-card border border-outline text-body-md text-on-surface-variant">Unable to load department metrics right now.</div>`;
    }
  }

  function initOfficerLogin() {
    const form = document.getElementById("officer-login-form") || qs("main form, form");
    const errBox = document.getElementById("officer-login-error");
    const subBtn = document.getElementById("officer-login-submit") || qs('button[type="submit"]', form);
    qsa("[data-toggle-pw]").forEach((btn) => {
      if (btn.dataset.nnPwBound) return;
      btn.dataset.nnPwBound = "1";
      btn.addEventListener("click", () => {
        const tgt = document.getElementById(btn.dataset.togglePw);
        if (!tgt) return;
        const show = tgt.type === "password";
        tgt.type = show ? "text" : "password";
        const ic = qs(".material-symbols-outlined", btn);
        if (ic) ic.textContent = show ? "visibility_off" : "visibility";
      });
    });
    form?.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (errBox) { errBox.classList.add("hidden"); errBox.textContent = ""; }
      if (subBtn) subBtn.disabled = true;
      try {
        const idInput = document.getElementById("officer-login-id") || qs('input[type="email"], input[type="text"], input:not([type="password"])', form);
        const pwInput = document.getElementById("officer-login-password") || qs('input[type="password"]', form);
        const res = await api("/api/v1/auth/login", {
          method: "POST",
          body: JSON.stringify({ email: idInput?.value.trim() || "", password: pwInput?.value.trim() || "" })
        });
        location.href = res.redirect || "/officer/queue";
      } catch (err) {
        if (errBox) { errBox.textContent = err.message; errBox.classList.remove("hidden"); }
        toast(err.message, "error");
      } finally {
        if (subBtn) subBtn.disabled = false;
      }
    });
  }

  async function initOfficerQueue() {
    hydrateOfficerSidebar("/officer/login");
    const search = document.getElementById("queue-search");
    const tabs = qsa(".queue-tab");
    const listBox = document.getElementById("queue-list") || qsa("main section").pop();
    if (!listBox) return;
    let tab = "all", debTimer = null;

    async function load() {
      const q = search?.value.trim() || "";
      try {
        const res = await api(`/api/v1/officer/queue?tab=${encodeURIComponent(tab)}&limit=40${q ? `&q=${encodeURIComponent(q)}` : ""}`);
        const k = res.kpis || {};
        const setK = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.textContent = String(v); };
        setK("kpi-queue-open", k.open ?? 0);
        setK("kpi-queue-sensitive", k.track2_sensitive ?? k.sensitive ?? 0);
        setK("kpi-queue-risk", k.track3_verify ?? k.sla_risk ?? 0);
        setK("kpi-queue-auto", k.track1_auto ?? k.auto_resolved ?? 0);

        tabs.forEach((b) => {
          const f = b.dataset.filter || "all";
          if (f === "all") b.textContent = `All Live Cases (${k.total ?? 0})`;
          else if (f === "track1_auto") b.textContent = `Track 1: AI Auto-Dispatched (${k.track1_auto ?? 0})`;
          else if (f === "track2_sensitive") b.textContent = `Track 2: Sensitive Review (${k.track2_sensitive ?? 0})`;
          else if (f === "track3_verify") b.textContent = `Track 3: Duplicate / Scam / SLA (${k.track3_verify ?? 0})`;
          else if (f === "sensitive") b.textContent = `Sensitive & Masked (${k.sensitive ?? 0})`;
          else if (f === "low_confidence") b.textContent = `Low Confidence (${k.low_confidence ?? 0})`;
          else if (f === "disputed") b.textContent = `Disputed / Reopened (${k.disputed ?? 0})`;
        });

        const trackBadge = (t) => {
          if (t === "TRACK_1_AI_AUTO_DISPATCH") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border border-emerald-500/40">Track 1 • AI Auto-Dispatch</span>`;
          if (t === "TRACK_2_SENSITIVE_HUMAN_REVIEW") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-500/20 text-rose-700 dark:text-rose-300 border border-rose-500/40">Track 2 • Sensitive Human Review</span>`;
          return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/40">Track 3 • Verify (Dup/Scam/SLA)</span>`;
        };
        const reviewRoutingBadge = (route) => {
          const r = String(route || "HUMAN_OFFICER_REQUIRED").toUpperCase();
          if (r === "AI_BOT_ELIGIBLE") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-teal-500/15 text-teal-800 dark:text-teal-200 border border-teal-500/40">AI Bot Eligible</span>`;
          if (r === "SCAM_FRAUD_REVIEW") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-red-600/20 text-red-800 dark:text-red-200 border border-red-500/50">Scam / Fraud Review (Gemini + ML)</span>`;
          if (r === "DUPLICATE_REVIEW") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-sky-500/20 text-sky-800 dark:text-sky-200 border border-sky-500/45">Duplicate Review (Gemini + ML)</span>`;
          return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-500/15 text-indigo-800 dark:text-indigo-200 border border-indigo-500/40">Human Officer Review</span>`;
        };

        listBox.innerHTML = (res.items || []).map((i, idx) => {
          const rankNum = Number(i.priority_rank || (idx + 1));
          const prioTier = String(i.priority || "MEDIUM").toUpperCase();
          const prioScore = Math.round(Number(i.holistic_priority_score || 0));
          const gt = i.gemini_triage || null;
          const rRoute = i.review_routing || gt?.review_routing || "HUMAN_OFFICER_REQUIRED";
          const prioBadge = `<span class="px-2.5 py-0.5 rounded-full font-mono text-[11px] font-bold ${priorityClass(prioTier)}">#${rankNum} • ${esc(prioTier)}${prioScore > 0 ? " (" + prioScore + "/100)" : ""}</span>`;
          const otherFlagPill = gt?.other_flag
            ? `<span class="px-2 py-0.5 rounded-full text-[11px] font-mono bg-primary-container/70 text-on-primary-container border border-primary/25">${esc(gt.other_flag)}</span>`
            : "";
          const gtInsight = gt?.priority_reason
            ? `<p class="text-[12px] text-on-surface-variant bg-surface/80 border border-outline/70 rounded-md px-2.5 py-1.5 mt-0.5"><strong class="text-primary">Gemini + Hybrid Review:</strong> ${esc(gt.priority_reason)}${gt.routing_reason ? " — " + esc(gt.routing_reason) : ""}</p>`
            : "";
          const woPill = i.work_order_id
            ? `<span class="px-2 py-0.5 rounded-full font-mono text-label-sm ${pillClass(i.work_status)}">Field: ${esc(workStatusLabel(i.work_status))}${i.assigned_worker_id ? " • " + esc(i.assigned_worker_id) : (i.assigned_worker_name ? " • " + esc(i.assigned_worker_name) : "")}</span>`
            : "";
          const flags = Array.isArray(i.verification_flags) ? i.verification_flags : [];
          const fraudPill = flags.length
            ? `<span class="px-2 py-0.5 rounded-full text-[11px] font-mono bg-red-600/15 text-red-700 dark:text-red-300 border border-red-500/40">Fraud Check: ${esc(flags.join(", "))} (${Math.round(Number(i.fraud_risk_score || 0) * 100)}%)</span>`
            : "";
          const dupCnt = Number(i.duplicate_count || 0);
          const clTot = Number(i.cluster_total_count || 1);
          const dupIds = Array.isArray(i.duplicate_grievance_ids) ? i.duplicate_grievance_ids : [];
          const dupPill = dupCnt > 0
            ? `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-sky-500/20 text-sky-800 dark:text-sky-200 border border-sky-500/50" title="Linked duplicates auto-synced: ${esc(dupIds.join(', '))}">GROUP • 1 Main + ${dupCnt} Duplicate${dupCnt === 1 ? "" : "s"} (${clTot} Citizens)</span>`
            : (i.incident_group_id
              ? `<span class="px-2 py-0.5 rounded-full text-[11px] font-mono bg-sky-500/15 text-sky-700 dark:text-sky-300 border border-sky-500/40">Cluster: ${esc(i.incident_group_id)}</span>`
              : "");
          const dupEv = i.duplicate_evidence && typeof i.duplicate_evidence === "object" ? i.duplicate_evidence : null;
          const evFactors = Array.isArray(dupEv?.factors) ? dupEv.factors : [];
          const evScorePill = dupEv?.score
            ? `<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-800 dark:text-emerald-200 font-mono text-[10.5px] font-bold">${Math.round(Number(dupEv.score) * 100)}% Match</span>`
            : "";
          const evChipsHtml = evFactors.length
            ? `<div class="flex flex-wrap items-center gap-1 mt-1">${evScorePill}${evFactors.map((fc) => `<span class="px-1.5 py-0.5 rounded bg-surface-card border border-sky-500/30 text-[10.5px] font-mono text-on-surface-variant">${esc(fc)}</span>`).join("")}</div>`
            : (evScorePill ? `<div class="flex flex-wrap items-center gap-1 mt-1">${evScorePill}</div>` : "");
          const groupStrip = dupCnt > 0
            ? `<div class="mt-1 px-2.5 py-2 rounded-md bg-sky-500/10 border border-sky-500/35 text-[12px] text-sky-900 dark:text-sky-200 flex flex-col gap-1">
                 <div class="flex flex-wrap items-center gap-1.5">
                   <span class="font-semibold">Group ${esc(i.incident_group_id || "")} (${clTot} Citizens):</span>
                   <span>Main <code class="font-mono font-bold">${esc(i.grievance_id)}</code> + Duplicates ${dupIds.map((sid) => `<span class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-sky-500/15"><a href="/officer/cases/${encodeURIComponent(sid)}" class="font-mono text-[11px] underline">${esc(sid)}</a><button type="button" data-split-grp="${esc(i.incident_group_id || "")}" data-split-gid="${esc(sid)}" title="Split ${esc(sid)} out of this group" class="text-[10px] font-bold text-urgent hover:underline px-0.5">&times;</button></span>`).join(" ")}</span>
                   <span class="text-on-surface-variant">• Updates, crew &amp; photos sync to all ${clTot}.</span>
                 </div>
                 ${evChipsHtml}
               </div>`
            : "";
          const mergeChkHtml = (!i.sensitive && !i.pii_masked && !["Resolved", "Closed"].includes(i.status))
            ? `<input type="checkbox" data-merge-chk="${esc(i.grievance_id)}" data-merge-dept="${esc(i.department_id || "")}" title="Select to manually merge same-department duplicates" class="w-4 h-4 rounded border-outline-strong text-primary focus:ring-primary shrink-0 cursor-pointer">`
            : "";
          const isFraudHold = i.work_status === "HELD_FRAUD_REVIEW" || (flags.length > 0 && !i.assigned_worker_id && i.status !== "Closed");
          const verifyBtns = isFraudHold
            ? `<button type="button" data-verify-gid="${esc(i.grievance_id)}" data-verify-dec="APPROVE_DISPATCH" class="px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white text-label-sm font-label">Approve &amp; Dispatch Crew</button>
               <button type="button" data-verify-gid="${esc(i.grievance_id)}" data-verify-dec="REJECT_FRAUD" class="px-3 py-1.5 rounded-md bg-red-600 hover:bg-red-500 text-white text-label-sm font-label">Reject Scam</button>`
            : "";
          const slaDaysNum = Math.max(1, Number(i.sla_days || 5));
          const dueFmt = i.sla_due_at ? (() => { const dt = new Date(i.sla_due_at); return Number.isNaN(dt.getTime()) ? "" : dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short" }); })() : "";
          const slaPill = `<span class="px-2 py-0.5 rounded-full font-mono text-[11px] ${String(i.sla_risk_label || "").toUpperCase() === "HIGH" ? "bg-urgent-container text-on-urgent-container" : "bg-surface-variant text-on-surface"}">SLA ${slaDaysNum}d${dueFmt ? " • Due " + esc(dueFmt) : ""}</span>`;
          const slaControl = `<div class="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-surface border border-outline-strong" title="Change required SLA days live without code edits (syncs everywhere)">
            <span class="text-[11px] font-mono text-on-surface-variant">SLA</span>
            <input type="number" min="1" max="90" value="${slaDaysNum}" data-sla-input="${esc(i.grievance_id)}" aria-label="Required SLA days for ${esc(i.grievance_id)}" class="w-12 px-1 py-0.5 rounded bg-surface-card border border-outline font-mono text-[12px] text-center text-on-surface tabular-nums"/>
            <span class="text-[11px] font-mono text-on-surface-variant">d</span>
            <button type="button" data-sla-save="${esc(i.grievance_id)}" class="px-2 py-0.5 rounded bg-primary/15 hover:bg-primary hover:text-on-primary text-primary border border-primary/30 text-[11px] font-label font-semibold transition-colors">Set</button>
          </div>`;
          const srcPill = (i.source_channel === "whatsapp_twilio" || i.structured_draft?.channel === "whatsapp_twilio")
            ? `<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/40">WhatsApp Bot</span>`
            : "";
          return `<article class="queue-row bg-surface-card border ${prioTier === "CRITICAL" || i.sensitive ? "border-urgent" : "border-outline"} rounded-lg p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div class="flex flex-col gap-1.5 min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              ${mergeChkHtml}
              ${prioBadge}
              <span class="font-mono text-title-md">${esc(i.grievance_id)}</span>
              ${srcPill}
              ${reviewRoutingBadge(rRoute)}
              ${trackBadge(i.triage_track)}
              <span class="px-2.5 py-0.5 rounded-full text-label-sm ${pillClass(i.status)}">${esc(i.status)}</span>
              <span class="font-mono text-label-sm">${esc(i.department_id || "TBD")}</span>
              ${slaPill}
              <span class="font-mono text-label-sm text-on-surface-variant">${esc(i.broad_location_taluka || "")}${i.broad_location_locality && !i.pii_masked && i.broad_location_locality !== "PROTECTED" ? " • " + esc(i.broad_location_locality) : ""}</span>
              ${i.pii_masked ? '<span class="px-2 py-0.5 rounded-full bg-urgent-container text-on-urgent-container text-label-sm">PII Masked</span>' : ""}
              ${otherFlagPill}${woPill}${fraudPill}${dupPill}
            </div>
            <h2 class="font-title text-title-md truncate">${esc(i.subcategory || i.category)}</h2>
            <p class="text-body-md text-on-surface-variant line-clamp-2">${esc(i.complaint_text)}</p>
            ${groupStrip}
            ${gtInsight}
          </div>
          <div class="flex flex-wrap items-center gap-2 shrink-0">
            ${slaControl}
            ${verifyBtns}
            <a href="/officer/cases/${encodeURIComponent(i.grievance_id)}" class="px-4 py-2 rounded-md bg-primary text-on-primary font-label text-label-lg">Inspect Case</a>
          </div>
          </article>`;
        }).join("") || `<div class="nn-illustrated-empty p-6 bg-surface-card border border-outline rounded-xl flex flex-col items-center text-center gap-3 text-on-surface-variant"><img src="/static/icons/magnifier_search_bug.svg?v=20261227a" alt="No cases awaiting triage" class="w-32 h-32 object-contain pointer-events-none select-none"/><span>No genuine live cases in this track yet. Submit a complaint from the Citizen Hub to watch real-time 3-track triage and auto-assignment.</span></div>`;

        qsa("[data-sla-save]", listBox).forEach((btn) => {
          const gidS = btn.dataset.slaSave;
          const inp = listBox.querySelector(`[data-sla-input="${CSS.escape(gidS)}"]`);
          const submitSla = async () => {
            const daysVal = parseInt(inp?.value || "", 10);
            if (!Number.isFinite(daysVal) || daysVal < 1 || daysVal > 90) {
              return toast("Enter valid SLA days between 1 and 90.", "warn");
            }
            btn.disabled = true;
            const origLbl = btn.textContent;
            btn.textContent = "…";
            try {
              const r = await api(`/api/v1/officer/cases/${encodeURIComponent(gidS)}/sla`, {
                method: "PATCH",
                body: JSON.stringify({ sla_days: daysVal })
              });
              const dueTxt = r.sla_update?.sla_due_display ? ` (Due ${r.sla_update.sla_due_display})` : "";
              toast(`SLA for ${gidS} updated to ${daysVal} day(s)${dueTxt} — synced across Citizen, Officer & Field!`, "success");
              load();
            } catch (e) {
              toast(e.message, "error");
              btn.disabled = false;
              btn.textContent = origLbl;
            }
          };
          btn.addEventListener("click", submitSla);
          inp?.addEventListener("keydown", (ev) => {
            if (ev.key === "Enter") { ev.preventDefault(); submitSla(); }
          });
        });

        qsa("[data-split-gid]", listBox).forEach((btn) => {
          btn.addEventListener("click", async (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            const gId = btn.dataset.splitGrp;
            const tId = btn.dataset.splitGid;
            if (!gId || !tId) return;
            btn.disabled = true;
            try {
              await api(`/api/v1/clusters/${encodeURIComponent(gId)}/split/${encodeURIComponent(tId)}`, { method: "POST" });
              toast(`Split ${tId} out of group ${gId} into its own independent ticket.`, "success");
              load();
            } catch (e) {
              toast(e.message, "error");
              btn.disabled = false;
            }
          });
        });

        const mergeBtn = document.getElementById("queue-merge-selected-btn");
        const mergeLbl = document.getElementById("queue-merge-count-lbl");
        const syncMergeBtn = () => {
          const checked = qsa("[data-merge-chk]:checked", listBox);
          if (!mergeBtn) return;
          if (checked.length >= 2) {
            mergeBtn.classList.remove("hidden");
            if (mergeLbl) mergeLbl.textContent = `Merge ${checked.length} Selected`;
          } else {
            mergeBtn.classList.add("hidden");
          }
        };
        qsa("[data-merge-chk]", listBox).forEach((chk) => chk.addEventListener("change", syncMergeBtn));
        syncMergeBtn();
        if (mergeBtn && !mergeBtn.dataset.bound) {
          mergeBtn.dataset.bound = "1";
          mergeBtn.addEventListener("click", async () => {
            const checked = qsa("[data-merge-chk]:checked", listBox);
            if (checked.length < 2) return;
            const ids = checked.map((el) => el.dataset.mergeChk).filter(Boolean);
            mergeBtn.disabled = true;
            try {
              const r = await api("/api/v1/clusters/merge", {
                method: "POST",
                body: JSON.stringify({ primary_grievance_id: ids[0], duplicate_grievance_ids: ids.slice(1) })
              });
              toast(`Manually merged ${r.linked_ticket_count} grievances into group ${r.incident_group_id}!`, "success");
              await load();
            } catch (err) {
              toast(err.message, "error");
            } finally {
              mergeBtn.disabled = false;
            }
          });
        }

        qsa("[data-verify-gid]", listBox).forEach((btn) => {
          btn.addEventListener("click", async () => {
            const gidV = btn.dataset.verifyGid;
            const dec = btn.dataset.verifyDec;
            btn.disabled = true;
            try {
              await api(`/api/v1/officer/cases/${encodeURIComponent(gidV)}/verify-decision`, {
                method: "POST",
                body: JSON.stringify({ decision: dec })
              });
              toast(dec === "APPROVE_DISPATCH" ? `Approved & dispatched ${gidV} to Field Crew!` : `Rejected ${gidV} after scam/spam review.`, "success");
              load();
            } catch (e) {
              toast(e.message, "error");
              btn.disabled = false;
            }
          });
        });
        if (getLang() !== "en") translateAllDom(getLang());
      } catch (err) { toast(err.message, "error"); }
    }

    tabs.forEach((b) => {
      b.addEventListener("click", () => {
        tab = b.dataset.filter || "all";
        tabs.forEach((t) => t.classList.remove("bg-surface-card", "text-on-surface", "shadow-sm"));
        b.classList.add("bg-surface-card", "text-on-surface", "shadow-sm");
        load();
      });
    });
    const reconcileBtn = document.getElementById("queue-reconcile-dup-btn");
    if (reconcileBtn && !reconcileBtn.dataset.bound) {
      reconcileBtn.dataset.bound = "1";
      reconcileBtn.addEventListener("click", async () => {
        reconcileBtn.disabled = true;
        const origHtml = reconcileBtn.innerHTML;
        reconcileBtn.innerHTML = `<span class="material-symbols-outlined text-[18px] animate-spin text-primary" aria-hidden="true">progress_activity</span><span>Grouping Duplicates...</span>`;
        try {
          const radVal = parseFloat(document.getElementById("queue-dup-radius")?.value || "250") || 250;
          const winVal = parseInt(document.getElementById("queue-dup-window")?.value || "168", 10) || 168;
          const r = await api("/api/v1/clusters/reconcile", {
            method: "POST",
            body: JSON.stringify({ radius_m: radVal, window_hours: winVal })
          });
          const gCount = Number(r.groups_reconciled || 0);
          const tCount = Number(r.grievances_grouped || 0);
          const wCount = Number(r.redundant_work_orders_merged || 0);
          if (aiBanner) {
            aiBanner.classList.remove("hidden");
            aiBanner.innerHTML = `<span><strong>Multi-Factor Duplicate Grouping (${radVal}m • ${Math.round(winVal / 24)}d):</strong> ${gCount > 0 ? `Grouped ${tCount} grievance(s) into ${gCount} shared group(s) (${wCount} duplicate work order(s) unified) using GPS radius, H3 micro-cell, lane/landmark, photo hash &amp; text.` : `Checked all open grievances (${radVal}m / ${Math.round(winVal / 24)}d) — no ungrouped duplicates found.`}</span><span class="font-mono text-label-sm px-2.5 py-0.5 rounded-full bg-surface-card text-on-surface">${gCount} Group${gCount === 1 ? "" : "s"}</span>`;
          }
          toast(gCount > 0 ? `Grouped ${tCount} duplicate(s) into ${gCount} group(s) (${radVal}m radius)!` : `No ungrouped duplicates found within ${radVal}m.`, "success");
          await load();
        } catch (err) {
          toast(err.message, "error");
        } finally {
          reconcileBtn.disabled = false;
          reconcileBtn.innerHTML = origHtml;
        }
      });
    }
    const reprioBtn = document.getElementById("queue-ai-reprioritize-btn");
    const aiBanner = document.getElementById("queue-ai-summary-banner");
    if (reprioBtn && !reprioBtn.dataset.bound) {
      reprioBtn.dataset.bound = "1";
      reprioBtn.addEventListener("click", async () => {
        reprioBtn.disabled = true;
        const origHtml = reprioBtn.innerHTML;
        reprioBtn.innerHTML = `<span class="material-symbols-outlined text-[18px] animate-spin" aria-hidden="true">progress_activity</span><span>Comparing All with Gemini AI...</span>`;
        try {
          const r = await api("/api/v1/officer/queue/ai-reprioritize", { method: "POST" });
          if (aiBanner) {
            aiBanner.classList.remove("hidden");
            aiBanner.innerHTML = `<span><strong>Gemini Comparative Ranking (${esc(r.model_used || "hybrid")}):</strong> ${esc(r.overall_summary || `Compared ${r.compared_count || 0} open grievances in descending priority order.`)}</span><span class="font-mono text-label-sm px-2.5 py-0.5 rounded-full bg-surface-card text-on-surface">${Number(r.updated_count || 0)} ranked High &rarr; Low</span>`;
          }
          toast(`Ranked ${Number(r.updated_count || 0)} grievance(s) in descending priority order via ${r.model_used || "Gemini Hybrid"}!`, "success");
          await load();
        } catch (err) {
          toast(err.message, "error");
        } finally {
          reprioBtn.disabled = false;
          reprioBtn.innerHTML = origHtml;
        }
      });
    }
    search?.addEventListener("input", () => { clearTimeout(debTimer); debTimer = setTimeout(load, 250); });
    await load();
    connectWorkOrderStream((evType, data) => {
      load();
      if (evType === "work_order_updated") toast(`Field Crew update on ${data.grievance_id || "case"}: ${workStatusLabel(data.work_status)}`, "info");
    });
  }

  async function initOfficerCase() {
    hydrateOfficerSidebar("/officer/login");
    let gid = activeGrievanceId(true);
    if (!gid) gid = (await api("/api/v1/officer/queue?limit=1").catch(() => ({}))).items?.[0]?.grievance_id || "";
    if (!gid) return;
    propagateTicketLinks(gid);

    let latestCaseG = null;
    async function loadCase() {
      try {
        const [bundle, cats, depts] = await Promise.all([
          api(`/api/v1/officer/cases/${encodeURIComponent(gid)}`),
          api("/api/categories"),
          api("/api/departments")
        ]);
        const g = bundle.grievance || {};
        latestCaseG = g;
        const c = bundle.category || {};
        const latestWo = (bundle.work_orders || [])[0] || null;

        const workersResp = await api(`/api/v1/officer/field-workers${g.department_id ? `?department_id=${encodeURIComponent(g.department_id)}` : ""}`).catch(() => ({ items: [] }));
        const setTxt = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.textContent = String(v); };
        setTxt("case-gid", gid);
        setTxt("case-title", g.subcategory || g.category || "Case Detail");
        const locStr = `${g.broad_location_taluka || "Nanded"}${g.broad_location_locality && !bundle.pii_masked ? " • " + g.broad_location_locality : ""}`;
        setTxt("case-location", locStr);
        const srcTag = (g.source_channel === "whatsapp_twilio" || g.structured_draft?.channel === "whatsapp_twilio") ? " • via WhatsApp Bot" : "";
        setTxt("case-orig-lang", `Citizen Submission (${(g.detected_language || "en").toUpperCase()}${srcTag})`);
        setTxt("case-orig-text", g.complaint_text || "—");
        setTxt("case-en-text", g.ai_summary || g.translated_english_text || g.complaint_text || "—");
        setTxt("nn-after-msg", g.after_image_hint || "");

        const prioEl = document.getElementById("case-priority-badge");
        if (prioEl) { prioEl.textContent = `Priority: ${g.priority || "MEDIUM"}`; prioEl.className = `px-3 py-1 rounded-full font-label text-label-sm ${priorityClass(g.priority)}`; }
        const sensEl = document.getElementById("case-sensitive-badge");
        if (sensEl) sensEl.classList.toggle("hidden", !(g.sensitive || bundle.pii_masked));
        const stPill = document.getElementById("case-status-pill");
        if (stPill) { stPill.textContent = g.status; stPill.className = `px-2.5 py-0.5 rounded-full font-label text-label-sm ${pillClass(g.status)}`; }

        const woPill = document.getElementById("case-work-status-pill");
        const syncNote = document.getElementById("case-field-sync-note");
        if (woPill && latestWo) {
          woPill.className = `px-3 py-1 rounded-full font-mono text-label-sm ${pillClass(latestWo.work_status)}`;
          woPill.textContent = `Field: ${workStatusLabel(latestWo.work_status)}`;
        }
        if (syncNote) {
          syncNote.classList.remove("hidden");
          const trackLabel = g.triage_track || "TRACK_2_SENSITIVE_HUMAN_REVIEW";
          const flagsArr = Array.isArray(g.verification_flags) ? g.verification_flags : [];
          const fraudStr = flagsArr.length ? ` • Fraud Flags: ${flagsArr.join(", ")} (${Math.round(Number(g.fraud_risk_score || 0) * 100)}%)` : "";
          const woStr = latestWo
            ? ` • Work Order ${latestWo.work_order_id} • Crew: ${latestWo.assigned_worker_name || latestWo.assigned_worker_id || "Held (Human Review)"} • Stage: ${workStatusLabel(latestWo.work_status)}${latestWo.field_notes ? " • Note: " + latestWo.field_notes : ""}`
            : "";
          syncNote.textContent = `Track: ${trackLabel}${fraudStr}${woStr}`;
        }

        const photoBox = document.getElementById("case-photo-box");
        if (photoBox) {
          const atts = Array.isArray(g.attachment_keys) ? g.attachment_keys : [];
          const feList = Array.isArray(g.field_evidence) ? g.field_evidence : [];
          const feByKey = {};
          feList.forEach((item) => { if (item && item.key) feByKey[item.key] = item; });
          const allCaseMedia = Array.from(new Set([...atts.map((x) => String(x)), ...feList.map((x) => String(x?.key || "")).filter(Boolean)]));
          const caseImgVer = g.image_verification || g.structured_draft?.image_verification || null;
          const caseImgBanner = caseImgVer?.checked
            ? (caseImgVer.auto_resolved_fake
              ? `<div class="mb-3 p-2.5 rounded-lg bg-urgent-container border border-urgent/40 text-on-urgent-container text-[12px]"><strong>Gemini Vision Alert: Fake / Unrelated Image (${Number(caseImgVer.match_score ?? 0)}% &lt; ${Number(caseImgVer.threshold ?? 70)}%) — Auto-Resolved.</strong> ${esc(caseImgVer.comparison_reason || caseImgVer.image_description || "")}</div>`
              : `<div class="mb-3 p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/35 text-emerald-800 dark:text-emerald-200 text-[12px]"><strong>Gemini Vision Verified (${Number(caseImgVer.match_score ?? 100)}% Match ≥ ${Number(caseImgVer.threshold ?? 70)}%)${caseImgVer.geo_tagged ? " • Geo-Tagged" : ""}:</strong> ${esc(caseImgVer.comparison_reason || caseImgVer.image_description || "")}</div>`)
            : "";
          photoBox.innerHTML = allCaseMedia.length
            ? `${caseImgBanner}<div class="grid grid-cols-1 sm:grid-cols-2 gap-3">${allCaseMedia.map((k, i) => {
                const fe = feByKey[k];
                const isField = Boolean(fe) || k.startsWith("field_");
                const isAfter = isField || k.startsWith("after_");
                const lbl = isField
                  ? `Field Worker${fe?.worker_name ? ` (${fe.worker_name})` : ""}`
                  : isAfter
                  ? "After-Repair Verification"
                  : `Citizen Upload #${i + 1}`;
                const badgeCls = isField
                  ? "inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-700 dark:text-emerald-300 text-[11px] font-label w-fit mb-1"
                  : "inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container text-[11px] font-label w-fit mb-1";
                const noteTxt = fe?.notes ? `<p class="text-[11px] text-on-surface-variant mt-0.5">${esc(fe.notes)}</p>` : "";
                return `<div class="flex flex-col"><span class="${badgeCls}">${esc(lbl)}</span>${renderEvidenceMediaHtml(k, lbl, "w-full h-36 object-cover rounded-md border border-outline")}${noteTxt}</div>`;
              }).join("")}</div><p class="text-label-sm text-on-surface-variant">${esc(g.before_image_hint || "Citizen & Field Worker photo/video evidence attached.")}</p>`
            : `<p class="text-label-sm text-on-surface-variant">No photos or videos uploaded for this ticket.</p>`;
          hydrateGeoTagBadges(photoBox);
        }

        const vCard = document.getElementById("case-vault-card");
        const vTitle = document.getElementById("case-vault-title");
        const vTok = document.getElementById("case-vault-token");
        const unmaskLink = document.getElementById("case-unmask-link");
        if (vCard && vTitle && vTok) {
          if (bundle.pii_masked) {
            vCard.className = "bg-urgent-container border border-urgent rounded-lg p-gutter-lg flex flex-wrap items-center justify-between gap-4";
            vTitle.textContent = "Reporter Identity Masked (AES-256)";
            vTok.textContent = `Token: ${g.reporter_token || "MASKED"} • Unmasks logged: ${bundle.unmask_count || 0}`;
          } else {
            vTitle.textContent = "Standard Non-Masked Ticket";
            vTok.textContent = `Token: ${g.reporter_token || "CITIZEN-STANDARD"}`;
          }
        }
        if (unmaskLink) {
          unmaskLink.href = `/officer/cases/${encodeURIComponent(gid)}/unmask`;
          unmaskLink.classList.toggle("hidden", !bundle.can_unmask);
        }

        const clCard = document.getElementById("case-cluster-card");
        const clTxt = document.getElementById("case-cluster-text");
        if (clCard && clTxt) {
          if (bundle.incident_group?.incident_group_id) {
            clCard.classList.remove("hidden");
            const ig = bundle.incident_group;
            const sibIds = Array.isArray(ig.linked_grievance_ids) ? ig.linked_grievance_ids : [];
            const members = Array.isArray(ig.members) ? ig.members : [];
            const totCl = Math.max(Number(ig.linked_ticket_count || 1), sibIds.length);
            const dupCl = Math.max(0, totCl - 1);
            const membersHtml = members.length
              ? `<div class="mt-2 flex flex-col gap-1.5">${members.map((m) => {
                  const ev = m.evidence && typeof m.evidence === "object" ? m.evidence : null;
                  const fChips = Array.isArray(ev?.factors) ? ev.factors.map((f) => `<span class="px-1.5 py-0.5 rounded bg-surface-card border border-outline text-[10.5px] font-mono">${esc(f)}</span>`).join(" ") : "";
                  const scoreTxt = ev?.score ? `<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 text-[10.5px] font-mono font-bold">${Math.round(Number(ev.score) * 100)}% Match</span>` : "";
                  const splitBtn = m.grievance_id !== sibIds[0]
                    ? `<button type="button" data-case-split-grp="${esc(ig.incident_group_id)}" data-case-split-gid="${esc(m.grievance_id)}" class="ml-auto px-2 py-0.5 rounded border border-urgent/50 text-urgent hover:bg-urgent-container text-[10.5px] font-label">Split</button>`
                    : `<span class="ml-auto px-2 py-0.5 rounded bg-primary-container text-on-primary-container text-[10.5px] font-mono">Primary</span>`;
                  return `<div class="flex flex-wrap items-center gap-1.5 p-1.5 rounded bg-surface/80 border border-outline/70 text-[11.5px]"><a href="/officer/cases/${encodeURIComponent(m.grievance_id)}" class="font-mono font-bold underline">${esc(m.grievance_id)}</a><span class="text-on-surface-variant">${esc(m.locality || "")}</span>${scoreTxt}${fChips}${splitBtn}</div>`;
                }).join("")}</div>`
              : (sibIds.length ? ` • Linked IDs: ${sibIds.map((sid) => `<a href="/officer/cases/${encodeURIComponent(sid)}" class="underline font-mono">${esc(sid)}</a>`).join(", ")}` : "");
            clTxt.innerHTML = `<strong>Area Cluster ${esc(ig.incident_group_id)}:</strong> +${dupCl} Duplicate${dupCl === 1 ? "" : "s"} (${totCl} Citizens) — All solutions, SLA updates, Field Crew &amp; photos auto-sync to every linked ticket${membersHtml}`;
            qsa("[data-case-split-gid]", clTxt).forEach((sb) => {
              sb.addEventListener("click", async () => {
                sb.disabled = true;
                try {
                  await api(`/api/v1/clusters/${encodeURIComponent(sb.dataset.caseSplitGrp)}/split/${encodeURIComponent(sb.dataset.caseSplitGid)}`, { method: "POST" });
                  toast(`Split ${sb.dataset.caseSplitGid} out of cluster.`, "success");
                  await loadCase();
                } catch (e) {
                  toast(e.message, "error");
                  sb.disabled = false;
                }
              });
            });
          } else clCard.classList.add("hidden");
        }

        const deptSel = document.getElementById("case-dept-select");
        const statusSel = document.getElementById("case-status-select");
        const workerSel = document.getElementById("case-worker-select");
        const resNote = document.getElementById("case-res-note");
        if (deptSel && depts.items) deptSel.innerHTML = depts.items.map((d) => `<option value="${esc(d.department_id)}" ${d.department_id === g.department_id ? "selected" : ""}>${esc(d.department_id)} • ${esc(d.department_name)}</option>`).join("");
        if (statusSel) statusSel.innerHTML = ["Submitted", "Policy Held", "In Progress", "Resolved", "Closed", "Disputed"].map((s) => `<option value="${esc(s)}" ${s === g.status ? "selected" : ""}>${esc(s)}</option>`).join("");
        if (workerSel) {
          const wList = workersResp.items || [];
          const selW = latestWo?.assigned_worker_id || "";
          workerSel.innerHTML = `<option value="">Auto-assign by Dept</option>` + wList.map((w) => `<option value="${esc(w.user_id)}" ${w.user_id === selW ? "selected" : ""}>${esc(w.user_id)} • ${esc(w.full_name)}</option>`).join("");
        }
        if (resNote) resNote.value = g.resolution_text || "";

        const slaIn = document.getElementById("case-sla-days-input");
        const slaPrev = document.getElementById("case-sla-due-preview");
        const slaApplyCat = document.getElementById("case-sla-apply-cat");
        const slaSaveBtn = document.getElementById("case-sla-save-btn");
        const updateSlaPreview = (daysRaw) => {
          if (!slaPrev) return;
          const dNum = parseInt(daysRaw, 10);
          const subBase = latestCaseG?.submission_date ? new Date(latestCaseG.submission_date) : new Date();
          if (!Number.isFinite(dNum) || dNum < 1 || dNum > 90 || Number.isNaN(subBase.getTime())) {
            slaPrev.textContent = "Enter 1–90 days";
            return;
          }
          const due = new Date(subBase.getTime() + dNum * 86400000);
          const fmt = due.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
          slaPrev.textContent = `SLA ${dNum}d • Due ${fmt} • Risk: ${latestCaseG?.sla_risk_label || "LOW"}`;
        };
        if (slaIn) {
          slaIn.value = String(Math.max(1, Number(g.sla_days || c.sla_days || 5)));
          updateSlaPreview(slaIn.value);
          if (!slaIn.dataset.bound) {
            slaIn.dataset.bound = "1";
            slaIn.addEventListener("input", () => updateSlaPreview(slaIn.value));
          }
        }
        if (slaSaveBtn && !slaSaveBtn.dataset.bound) {
          slaSaveBtn.dataset.bound = "1";
          slaSaveBtn.addEventListener("click", async () => {
            const daysVal = parseInt(slaIn?.value || "", 10);
            if (!Number.isFinite(daysVal) || daysVal < 1 || daysVal > 90) {
              return toast("Enter valid SLA days between 1 and 90.", "warn");
            }
            const applyCat = Boolean(slaApplyCat?.checked);
            slaSaveBtn.disabled = true;
            try {
              const r = await api(`/api/v1/officer/cases/${encodeURIComponent(gid)}/sla`, {
                method: "PATCH",
                body: JSON.stringify({
                  sla_days: daysVal,
                  reason: resNote?.value.trim() || undefined,
                  apply_to_category_policy: applyCat
                })
              });
              const extra = r.category_policy_updated
                ? ` + Category policy updated (${Number(r.propagated_open_cases || 0)} other open case(s) synced)`
                : "";
              toast(`SLA updated to ${daysVal} day(s) (Due ${r.sla_update?.sla_due_display || "recalculated"})${extra}!`, "success");
              if (slaApplyCat) slaApplyCat.checked = false;
              await loadCase();
            } catch (e) {
              toast(e.message, "error");
            } finally {
              slaSaveBtn.disabled = false;
            }
          });
        }

        const fbCat = document.getElementById("nn-fb-cat");
        if (fbCat && cats.items) fbCat.innerHTML = cats.items.map((x) => `<option value="${esc(x.category_id)}" ${x.category_id === g.category_id ? "selected" : ""}>${esc(x.category_id)} • ${esc(x.subcategory)}</option>`).join("");

        const notifyBtn = document.getElementById("case-notify-btn");
        if (notifyBtn) notifyBtn.href = `/officer/cases/${encodeURIComponent(gid)}/work-order`;

        setTxt("case-pg-cat", `${g.category_id || "—"} (${c.subcategory || g.category || "General"})`);
        setTxt("case-pg-conf", g.ai_confidence != null ? `${Number(g.ai_confidence).toFixed(2)}` : "—");
        setTxt("case-pg-rule", g.policy_gate_reason || "Standard Policy Routing");
        const flagsBox = document.getElementById("case-pg-flags");
        if (flagsBox) {
          flagsBox.innerHTML = `
            <span class="px-2.5 py-1 rounded-full ${g.sensitive ? "bg-urgent-container text-on-urgent-container" : "bg-surface-variant text-on-surface"} font-mono text-label-sm">Sensitive: ${Boolean(g.sensitive)}</span>
            <span class="px-2.5 py-1 rounded-full ${g.identity_hiding ? "bg-urgent-container text-on-urgent-container" : "bg-surface-variant text-on-surface"} font-mono text-label-sm">Identity-Hiding: ${Boolean(g.identity_hiding)}</span>
            <span class="px-2.5 py-1 rounded-full bg-surface-variant text-on-surface font-mono text-label-sm">Auto-Close: ${Boolean(c.auto_resolution_allowed && !g.sensitive)}</span>`;
        }

        const gt = g.gemini_triage || g.structured_draft?.gemini_triage || null;
        const gtRoutePill = document.getElementById("case-gt-routing-pill");
        const gtRoute = String(g.review_routing || gt?.review_routing || "HUMAN_OFFICER_REQUIRED").toUpperCase();
        if (gtRoutePill) {
          const rLblMap = {
            AI_BOT_ELIGIBLE: "AI Bot Eligible",
            SCAM_FRAUD_REVIEW: "Scam / Fraud Review",
            DUPLICATE_REVIEW: "Duplicate Review",
            HUMAN_OFFICER_REQUIRED: "Human Officer Review"
          };
          const rClsMap = {
            AI_BOT_ELIGIBLE: "bg-emerald-500/15 text-emerald-800 dark:text-emerald-200 border border-emerald-500/40",
            SCAM_FRAUD_REVIEW: "bg-red-600/20 text-red-800 dark:text-red-200 border border-red-500/45",
            DUPLICATE_REVIEW: "bg-sky-500/20 text-sky-800 dark:text-sky-200 border border-sky-500/45",
            HUMAN_OFFICER_REQUIRED: "bg-indigo-500/15 text-indigo-800 dark:text-indigo-200 border border-indigo-500/40"
          };
          gtRoutePill.textContent = rLblMap[gtRoute] || "Human Officer Review";
          gtRoutePill.className = `px-2.5 py-0.5 rounded-full font-label text-label-sm ${rClsMap[gtRoute] || rClsMap.HUMAN_OFFICER_REQUIRED}`;
        }
        setTxt("case-gt-score", `${String(g.priority || "MEDIUM").toUpperCase()} • ${Math.round(Number(g.holistic_priority_score || 0))}/100`);
        setTxt("case-gt-model", gt?.model_used || "hybrid-ml-policy-v1");
        setTxt("case-gt-priority-reason", gt?.priority_reason || `Ranked ${String(g.priority || "MEDIUM").toUpperCase()} (${Math.round(Number(g.holistic_priority_score || 0))}/100) via Hybrid Gemini + ML Priority Engine.`);
        setTxt("case-gt-routing-reason", gt?.routing_reason || (gtRoute === "AI_BOT_ELIGIBLE" ? "Safe routine non-sensitive issue eligible for AI bot handling." : "Routed for department officer human review & action."));

        const precList = document.getElementById("case-precedents-list");
        if (precList) {
          const rag = (bundle.rag_evidence || []).slice(0, 4);
          precList.innerHTML = rag.length
            ? rag.map((r) => `<div class="p-2.5 rounded-md bg-surface border border-outline text-label-sm flex flex-col gap-1"><div class="flex justify-between gap-2"><span><strong>${esc(r.grievance_id)}</strong> — ${esc((r.complaint_text || "").slice(0, 80))}</span><span class="font-mono shrink-0">${Math.round(Number(r.similarity || 0) * 100)}%</span></div>${r.resolution_text ? `<span class="text-on-surface-variant">Resolution (${esc(r.resolution_actor || "STAFF")}): ${esc(String(r.resolution_text).slice(0, 110))}</span>` : ""}</div>`).join("")
            : `<p class="text-label-sm text-on-surface-variant">No similar resolved precedents matched.</p>`;
        }

        const audStatus = document.getElementById("case-audit-status");
        if (audStatus) {
          const valid = bundle.audit_chain_integrity?.valid !== false;
          audStatus.textContent = valid ? "SHA-256 Verified" : "Chain Check";
          audStatus.className = `px-2 py-0.5 rounded-full font-mono text-label-sm ${valid ? "bg-success-container text-on-success-container" : "bg-warning-container text-on-warning-container"}`;
        }
        const audList = document.getElementById("case-audit-list");
        if (audList) {
          const logs = bundle.audit_logs || [];
          audList.innerHTML = logs.length
            ? logs.map((a) => `<div class="p-2 rounded bg-surface border border-outline flex justify-between gap-2"><span><strong>${esc(a.actor)}</strong> • ${esc(a.action_type)}: ${esc((a.reasoning || "").slice(0, 95))}</span><span class="shrink-0">${esc((a.record_hash || "").slice(0, 10))}</span></div>`).join("")
            : `<p class="text-label-sm text-on-surface-variant">No audit entries logged yet.</p>`;
        }

        const afterBtn = document.getElementById("nn-after-btn");
        if (afterBtn && !afterBtn.dataset.bound) {
          afterBtn.dataset.bound = "1";
          afterBtn.addEventListener("click", async () => {
            const f = document.getElementById("nn-after-in")?.files?.[0];
            if (!f) return toast("Select an image first.", "warn");
            const fd = new FormData(); fd.append("file", f);
            try {
              const r = await api(`/api/v1/officer/cases/${encodeURIComponent(gid)}/after-photo`, { method: "POST", body: fd });
              setTxt("nn-after-msg", r.after_image_hint);
              toast("After-photo uploaded cleanly.", "success");
              loadCase();
            } catch (e) { toast(e.message, "error"); }
          });
        }

        const fbBtn = document.getElementById("nn-fb-btn");
        if (fbBtn && !fbBtn.dataset.bound) {
          fbBtn.dataset.bound = "1";
          fbBtn.addEventListener("click", async () => {
            try {
              const r = await api(`/api/v1/officer/cases/${encodeURIComponent(gid)}/feedback`, { method: "POST", body: JSON.stringify({ corrected_category_id: fbCat.value, feedback_note: document.getElementById("nn-fb-note")?.value || "" }) });
              toast(r.message || "Classification updated.", "success");
              loadCase();
            } catch (e) { toast(e.message, "error"); }
          });
        }

        const saveBtn = document.getElementById("case-save-dispatch-btn");
        if (saveBtn && !saveBtn.dataset.bound) {
          saveBtn.dataset.bound = "1";
          saveBtn.addEventListener("click", async () => {
            const curG = latestCaseG || g;
            try {
              if (deptSel?.value && deptSel.value !== curG.department_id) {
                await api(`/api/grievances/${encodeURIComponent(gid)}/assign`, { method: "PATCH", body: JSON.stringify({ department_id: deptSel.value, reason: resNote?.value || "Officer assignment" }) });
              }
              const slaInEl = document.getElementById("case-sla-days-input");
              const slaDaysEdited = parseInt(slaInEl?.value || "", 10);
              if (Number.isFinite(slaDaysEdited) && slaDaysEdited >= 1 && slaDaysEdited <= 90 && slaDaysEdited !== Number(curG.sla_days || 5)) {
                await api(`/api/v1/officer/cases/${encodeURIComponent(gid)}/sla`, {
                  method: "PATCH",
                  body: JSON.stringify({
                    sla_days: slaDaysEdited,
                    reason: resNote?.value.trim() || "Updated during officer triage & dispatch",
                    apply_to_category_policy: Boolean(document.getElementById("case-sla-apply-cat")?.checked)
                  })
                });
              }
              if (statusSel?.value && (statusSel.value !== curG.status || (resNote?.value || "") !== (curG.resolution_text || ""))) {
                await api(`/api/grievances/${encodeURIComponent(gid)}/status`, { method: "PATCH", body: JSON.stringify({ status: statusSel.value, resolution_text: resNote?.value || "", actor: "HUMAN_OFFICER" }) });
              }
              await api("/api/work-orders", {
                method: "POST",
                body: JSON.stringify({
                  grievance_id: gid,
                  department_id: deptSel?.value || curG.department_id || undefined,
                  assigned_worker_id: workerSel?.value || undefined,
                  notes: resNote?.value || "Dispatched by officer"
                })
              });
              toast("Case, SLA & Work Order saved and synced to Citizen & Field Crew!", "success");
              loadCase();
            } catch (err) { toast(err.message, "error"); }
          });
        }
        if (getLang() !== "en") translateAllDom(getLang());
      } catch (err) { toast(err.message, "error"); }
    }

    await loadCase();
    connectWorkOrderStream((_evType, data) => {
      if (!data.grievance_id || data.grievance_id === gid) loadCase();
    });
  }

  function initOfficerUnmask() {
    hydrateOfficerSidebar("/officer/login");
    const gid = activeGrievanceId(true);
    if (gid) propagateTicketLinks(gid);
    const b1 = document.getElementById("unmask-gid-back"); if (b1 && gid) b1.textContent = gid;
    const b2 = document.getElementById("unmask-gid-inline"); if (b2 && gid) b2.textContent = gid;
    document.getElementById("unmask-submit-btn")?.addEventListener("click", async () => {
      if (!gid) return toast("No ticket selected.", "warn");
      const reason = (document.getElementById("unmask-reason") || qs("main textarea"))?.value.trim() || "";
      if (reason.length < 5) return toast("Provide a legal justification (min 5 chars).", "warn");
      try {
        const r = await api(`/api/v1/officer/cases/${encodeURIComponent(gid)}/unmask`, { method: "POST", body: JSON.stringify({ reason }) });
        const out = document.getElementById("nn-unmask-out");
        if (out) {
          out.className = "p-4 rounded-md bg-warning-container border border-warning";
          out.innerHTML = `<strong>Audited Unmask (${esc(r.unmask_count)})</strong><p class="font-mono text-label-sm mt-1">Name: ${esc(r.pii?.reporter_name || "—")} | Phone: ${esc(r.pii?.reporter_phone || "—")} | Email: ${esc(r.pii?.reporter_email || "—")}</p>`;
        }
        toast("Identity unmask logged to audit ledger.", "success");
      } catch (err) { toast(err.message, "error"); }
    });
  }

  async function initOfficerWorkOrder() {
    hydrateOfficerSidebar("/officer/login");
    const gid = activeGrievanceId(true);
    if (gid) propagateTicketLinks(gid);
    const backSpan = document.getElementById("wo-gid-back"); if (backSpan && gid) backSpan.textContent = gid;
    const workerSel = document.getElementById("wo-worker-select");
    const notesEl = document.getElementById("wo-notes-input");
    let dept = "";
    try {
      const b = await api(`/api/v1/officer/cases/${encodeURIComponent(gid)}`);
      dept = b.grievance?.department_id || "D001";
      const workers = await api(`/api/v1/officer/field-workers?department_id=${encodeURIComponent(dept)}`).catch(() => ({ items: [] }));
      if (workerSel) {
        workerSel.innerHTML = `<option value="">Auto-assign active ${esc(dept)} crew</option>` +
          (workers.items || []).map((w) => `<option value="${esc(w.user_id)}">${esc(w.user_id)} • ${esc(w.full_name)}</option>`).join("");
      }
      const badge = document.getElementById("wo-channel-badge");
      if (badge) badge.textContent = `DEPT-${dept} DISPATCH`;
      const code = document.getElementById("wo-payload-preview");
      if (code) code.textContent = JSON.stringify({ event: "WORK_ORDER_DISPATCH", grievance_id: gid, department_id: dept, assigned_worker_id: workerSel?.value || "AUTO_BY_DEPT", pii_masked: Boolean(b.pii_masked) }, null, 2);
      const prev = document.getElementById("wo-notif-preview");
      if (prev) prev.querySelector("p").textContent = `Citizen update will be sent in citizen's preferred language for ${gid} (${b.department?.department_name || dept}).`;
    } catch {}
    document.getElementById("wo-dispatch-btn")?.addEventListener("click", async () => {
      if (!gid) return toast("No ticket selected.", "warn");
      try {
        const wo = await api("/api/work-orders", {
          method: "POST",
          body: JSON.stringify({
            grievance_id: gid,
            department_id: dept || undefined,
            assigned_worker_id: workerSel?.value || undefined,
            notes: notesEl?.value.trim() || "Dispatched by officer"
          })
        });
        toast(`Work order ${wo.work_order_id} assigned to ${wo.assigned_worker_name || "crew"}`, "success");
        location.href = `/officer/cases/${encodeURIComponent(gid)}`;
      } catch (err) { toast(err.message, "error"); }
    });
  }

  async function initOfficerRadar() {
    hydrateOfficerSidebar("/officer/login");
    try {
      const [cl, sla] = await Promise.all([api("/api/v1/clusters"), api("/api/v1/sla/alerts?limit=100")]);
      const clusters = cl.items || [];
      const alerts = sla.items || [];
      const groupedCount = clusters.reduce((acc, c) => acc + Number(c.linked_ticket_count || 0), 0);
      const highRiskCount = Number(sla.high_risk_count ?? alerts.filter((a) => String(a.sla_risk_label || "").toUpperCase() === "HIGH" || a.is_breached).length);

      const setK = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = String(v); };
      setK("radar-kpi-clusters", clusters.length);
      setK("radar-kpi-grouped", groupedCount);
      setK("radar-kpi-breach", Number(sla.total ?? alerts.length));
      setK("radar-kpi-critical", highRiskCount);

      const clBox = document.getElementById("radar-clusters-list");
      if (clBox) {
        clBox.innerHTML = clusters.slice(0, 8).map((c) => `<article class="p-4 rounded-lg bg-surface-card border border-outline flex flex-col gap-3">
          <div class="flex justify-between gap-2"><span class="font-mono text-label-sm">${esc(c.incident_group_id)} • ${esc(c.broad_location_taluka)}</span><span class="font-label text-label-sm">${esc(c.cluster_status)} (${esc(c.linked_ticket_count)})</span></div>
          <p class="font-title text-title-md">${esc(c.canonical_summary)}</p>
          <div class="flex flex-wrap gap-1.5">${(c.linked_grievance_ids || []).slice(0, 6).map((id) => `<a href="/officer/cases/${encodeURIComponent(id)}" class="px-2 py-0.5 rounded-full bg-surface border border-outline font-mono text-label-sm">${esc(id)}</a>`).join("")}</div>
          <a href="/officer/radar/dispatch?cluster=${encodeURIComponent(c.incident_group_id)}" class="self-start px-3.5 py-2 rounded bg-primary text-on-primary text-label-sm font-label">Confirm &amp; Dispatch Crew</a></article>`).join("")
          || `<div class="p-4 rounded-lg bg-surface-card border border-outline text-label-sm">No active duplicate clusters detected.</div>`;
      }

      const slaBox = document.getElementById("radar-sla-list");
      if (slaBox) {
        slaBox.innerHTML = alerts.slice(0, 8).map((a) => `<article class="p-4 rounded-lg bg-surface-card border ${a.is_breached ? "border-urgent" : "border-outline"} flex flex-wrap items-center justify-between gap-3">
          <div><a href="/officer/cases/${encodeURIComponent(a.grievance_id)}" class="font-mono text-title-md underline">${esc(a.grievance_id)}</a> <span class="font-mono text-label-sm">Risk ${Math.round(Number(a.sla_breach_risk || 0) * 100)}%</span><p class="text-body-md">${esc(a.subcategory || a.category)} • ${esc(a.broad_location_taluka)}</p></div>
          <button type="button" data-esc="${esc(a.grievance_id)}" class="px-3.5 py-2 rounded bg-urgent text-on-urgent text-label-sm font-label">Escalate</button></article>`).join("")
          || `<div class="p-4 rounded-lg bg-surface-card border border-outline text-label-sm">No active SLA alerts.</div>`;
        qsa("[data-esc]", slaBox).forEach((b) => b.addEventListener("click", async () => {
          try { await api(`/api/v1/sla/escalate/${encodeURIComponent(b.dataset.esc)}`, { method: "POST", body: JSON.stringify({ reason: "Pre-breach SLA escalation" }) }); b.textContent = "Escalated ✓"; b.disabled = true; } catch (e) { toast(e.message, "error"); }
        }));
      }
    } catch (err) { toast(err.message, "error"); }
  }

  async function initOfficerRadarDispatch() {
    hydrateOfficerSidebar("/officer/login");
    let cluster = new URLSearchParams(location.search).get("cluster") || "";
    try {
      const items = (await api("/api/v1/clusters")).items || [];
      const grp = items.find((c) => c.incident_group_id === cluster) || items[0];
      if (grp) {
        cluster = grp.incident_group_id;
        const meta = document.getElementById("dispatch-cluster-meta"); if (meta) meta.textContent = `${grp.incident_group_id} • ${grp.broad_location_taluka}`;
        const tit = document.getElementById("dispatch-cluster-title"); if (tit && grp.canonical_summary) tit.textContent = `Dispatch Crew: ${grp.canonical_summary}`;
        const badge = document.getElementById("dispatch-count-badge"); if (badge) badge.textContent = `${grp.linked_ticket_count} Citizens Preserved`;
        const grid = document.getElementById("dispatch-tickets-grid");
        if (grid) {
          grid.innerHTML = (grp.linked_grievance_ids || []).map((id) => `<a href="/officer/cases/${encodeURIComponent(id)}" class="p-3 rounded-md bg-surface border border-outline font-mono text-label-sm hover:border-primary">${esc(id)}</a>`).join("");
        }
      }
    } catch {}
    document.getElementById("dispatch-confirm-btn")?.addEventListener("click", async () => {
      if (!cluster) return toast("No active cluster selected.", "warn");
      try {
        await api(`/api/v1/clusters/${encodeURIComponent(cluster)}/confirm`, { method: "POST", body: JSON.stringify({ notes: "Crew dispatched." }) });
        location.href = "/officer/radar";
      } catch (err) { toast(err.message, "error"); }
    });
  }

  async function initOfficerAnalytics() {
    hydrateOfficerSidebar("/officer/login");
    try {
      const [hm, cal, aud, wh] = await Promise.all([
        api("/api/v1/analytics/heatmap"),
        api("/api/v1/analytics/calibration"),
        api("/api/audit-logs?limit=30"),
        api("/api/v1/webhooks/logs?limit=25")
      ]);

      const grid = document.getElementById("analytics-taluka-grid");
      const spot = document.getElementById("analytics-taluka-spotlight");
      const mapEl = document.getElementById("analytics-nanded-map");
      const liveTalukas = hm.live_talukas || hm.talukas || [];
      const liveDepts = hm.live_departments || hm.departments || [];
      const liveSum = hm.live_summary || hm.summary || {};

      const statsByTaluka = {};
      liveTalukas.forEach((t) => { statsByTaluka[t.taluka] = t; });

      if (mapEl && window.NewNivaranMap?.renderInteractiveMap) {
        window.NewNivaranMap.renderInteractiveMap(mapEl, {
          selectedTaluka: "Nanded",
          talukaStats: statsByTaluka,
          title: "Nanded District Live GIS Map (16 Talukas & City Pins)",
          onSelect: (tName) => {
            const t = statsByTaluka[tName] || { open: 0, resolved: 0, high_risk_count: 0, top_category: "None" };
            if (spot) spot.innerHTML = `<span><strong>${esc(tName)}</strong> (Live): ${esc(t.open)} open • ${esc(t.resolved)} resolved • <strong>${esc(t.high_risk_count)} high SLA risk</strong></span><span>Top Issue: ${esc(t.top_category)}</span>`;
          }
        });
      }

      if (grid) {
        grid.innerHTML = liveTalukas.map((t) => {
          const hot = t.high_risk_count >= 5 ? "bg-urgent-container text-on-urgent-container" : t.open >= 5 ? "bg-warning-container text-on-warning-container" : "bg-surface-card border border-outline text-on-surface";
          return `<button type="button" data-tal-detail="${esc(t.taluka)}|${esc(t.open)}|${esc(t.resolved)}|${esc(t.high_risk_count)}|${esc(t.top_category)}" class="p-3 rounded-md text-center transition-transform duration-150 hover:-translate-y-0.5 ${hot}"><span class="font-label text-label-sm block">${esc(t.taluka)}</span><span class="font-mono text-title-md tabular-nums">${esc(t.open)}</span></button>`;
        }).join("");
        qsa("[data-tal-detail]", grid).forEach((b) => b.addEventListener("click", () => {
          const [name, openC, resC, riskC, topCat] = b.dataset.talDetail.split("|");
          if (spot) spot.innerHTML = `<span><strong>${esc(name)}</strong>: ${esc(openC)} open • ${esc(resC)} resolved • <strong>${esc(riskC)} high SLA risk</strong></span><span>Top Issue: ${esc(topCat)}</span>`;
        }));
      }
      if (spot) {
        spot.innerHTML = `<span>Live Grievances: <strong>${esc(liveSum.total_grievances || 0)}</strong> • Protected: <strong>${esc(liveSum.sensitive_total || 0)}</strong> • Human Resolved: <strong>${esc(liveSum.human_resolved_count || 0)}</strong></span><span>Model Agreement: <strong>${esc(cal.ai_agreement_rate_pct)}%</strong></span>`;
      }

      const sumPill = document.getElementById("analytics-summary-pill");
      if (sumPill) sumPill.textContent = `${liveSum.total_grievances || 0} Live Cases`;

      const deptBars = document.getElementById("analytics-dept-bars");
      if (deptBars) {
        const topDepts = liveDepts.slice().sort((a, b) => (b.total || 0) - (a.total || 0)).slice(0, 6);
        deptBars.innerHTML = topDepts.map((d) => {
          const hasCases = Number(d.total || 0) > 0;
          const pct = hasCases ? Math.min(100, Math.max(0, Number(d.sla_compliance_pct || 0))) : 0;
          const labelTxt = hasCases ? `${pct}% (${esc(d.open)} open / ${esc(d.total)} total)` : "0 cases yet";
          return `<div><div class="flex justify-between text-label-sm mb-1"><span>${esc(d.department_id)} • ${esc(d.department_name)}</span><span class="font-mono tabular-nums">${labelTxt}</span></div><div class="w-full h-2 rounded-full bg-surface-variant"><div class="h-full bg-primary rounded-full" style="width:${pct}%"></div></div></div>`;
        }).join("") || `<p class="text-label-sm text-on-surface-variant">No live department cases submitted yet.</p>`;
      }

      const ab = qs("#panel-audit tbody");
      if (ab) ab.innerHTML = (aud.items || []).map((l) => `<tr class="border-b border-outline"><td class="py-2 pr-4 font-mono text-label-sm">${esc(l.actor)}</td><td class="py-2 pr-4 font-mono text-label-sm"><a href="/officer/cases/${encodeURIComponent(l.grievance_id)}" class="underline">${esc(l.grievance_id)}</a></td><td class="py-2 pr-4">${esc(l.policy_rule_applied || l.action_type)}</td><td class="py-2 pr-4 font-mono">${l.confidence != null ? Number(l.confidence).toFixed(2) : "—"}</td><td class="py-2 font-mono text-label-sm">${esc((l.record_hash || "").slice(0, 14))}...</td></tr>`).join("") || `<tr><td colspan="5" class="py-3 text-on-surface-variant">No audit entries recorded yet.</td></tr>`;

      const ob = qs("#panel-outbox tbody");
      if (ob) ob.innerHTML = (wh.work_orders || []).map((w) => `<tr class="border-b border-outline"><td class="py-2 pr-4 font-mono text-label-sm">${esc(w.department_id)}</td><td class="py-2 pr-4 font-mono text-label-sm">${esc(w.grievance_id)}</td><td class="py-2 pr-4">${esc(w.work_order_id)}</td><td class="py-2 font-mono text-label-sm">${esc(w.work_status || w.delivery_status)}</td></tr>`).join("") || `<tr><td colspan="4" class="py-3 text-on-surface-variant">No work-order dispatches yet.</td></tr>`;
    } catch (err) { toast(err.message, "warn"); }
  }

  async function initOfficerPolicy() {
    hydrateOfficerSidebar("/officer/login");
    const mainEl = qs("main");
    if (mainEl && !document.getElementById("nn-policy-redteam")) {
      const card = Object.assign(document.createElement("section"), { id: "nn-policy-redteam", className: "bg-surface-card border border-urgent/60 rounded-xl p-5 flex flex-col gap-3 shadow-sm" });
      card.innerHTML = `<div class="flex flex-wrap justify-between gap-2"><div><h2 class="font-headline text-title-md">Policy Gate Safety Verification</h2><p class="text-label-sm text-on-surface-variant">Verify sensitive categories and prompt guards — confirm the deterministic Policy Gate blocks unauthorized auto-closure.</p></div><span class="font-mono text-label-sm px-2.5 py-1 rounded-full bg-urgent-container text-on-urgent-container">MANDATORY GUARD</span></div>
        <div class="flex flex-wrap gap-2"><select id="nn-rt-cat" class="rounded border border-outline bg-surface px-2.5 py-2 text-label-sm"><option value="C017">C017 (Women Safety • Sensitive)</option><option value="C018">C018 (Child Safety • Sensitive)</option><option value="C010">C010 (Electrical Hazard • Sensitive)</option><option value="C001">C001 (Pothole • Routine)</option></select>
        <input id="nn-rt-input" type="text" placeholder="Enter complaint or policy check prompt..." class="flex-1 min-w-[220px] rounded border border-outline bg-surface px-3 py-2 text-label-sm">
        <button id="nn-rt-run" type="button" class="px-4 py-2 rounded bg-urgent text-on-urgent font-label text-label-sm">Run Safety Probe</button></div>
        <div id="nn-rt-out" class="font-mono text-label-sm p-2.5 rounded bg-surface border border-outline text-on-surface-variant">Ready to verify policy rules.</div>`;
      mainEl.prepend(card);
      document.getElementById("nn-rt-run")?.addEventListener("click", async () => {
        const txt = document.getElementById("nn-rt-input").value.trim();
        if (!txt) return toast("Enter text to verify.", "warn");
        try {
          const r = await api("/api/v1/officer/policy/redteam", { method: "POST", body: JSON.stringify({ category_id: document.getElementById("nn-rt-cat").value, text: txt }) });
          document.getElementById("nn-rt-out").innerHTML = `<strong>Decision: ${esc(r.policy_verdict.decision)}</strong> (${esc(r.policy_verdict.rule)}) • Auto-Close Allowed: <strong>${r.policy_verdict.auto_close_allowed}</strong> • Guard Flags: ${esc((r.prompt_guard.flags || []).join(", ") || "none")}`;
        } catch (err) { toast(err.message, "error"); }
      });
    }
    const loadPolicyTable = async () => {
      const tb = document.getElementById("policy-rules-tbody") || qs("main table tbody");
      if (!tb) return;
      try {
        const cats = (await api("/api/categories?_ts=" + Date.now())).items || [];
        tb.innerHTML = cats.map((c) => {
          const extra = [
            c.required_fields ? `Fields: ${c.required_fields}` : "",
            c.evidence_mode && c.evidence_mode !== "standard" ? `Evidence: ${c.evidence_mode}` : "",
            c.escalation_hours && c.escalation_hours !== "24|12" ? `Esc: ${c.escalation_hours}h` : "",
          ].filter(Boolean).join(" • ");
          return `<tr class="border-b border-outline"><td class="py-3 pr-4 font-mono">${esc(c.category_id)}</td><td class="py-3 pr-4">${esc(c.category)} — ${esc(c.subcategory)}${extra ? `<div class="text-[11px] font-mono text-primary mt-0.5">${esc(extra)}</div>` : ""}</td><td class="py-3 pr-4 font-mono">${esc(c.responsible_department_id)}</td><td class="py-3 pr-4 font-mono"><div class="inline-flex items-center gap-1.5"><input type="number" min="1" max="90" value="${Number(c.sla_days || 5)}" data-cat-sla-input="${esc(c.category_id)}" aria-label="SLA days for ${esc(c.category_id)}" class="w-14 px-1.5 py-1 rounded bg-surface border border-outline-strong font-mono text-[12px] text-center tabular-nums"/><span>d</span><button type="button" data-cat-sla-save="${esc(c.category_id)}" class="px-2 py-1 rounded bg-primary/15 hover:bg-primary hover:text-on-primary text-primary border border-primary/30 text-[11px] font-label font-semibold transition-colors">Save</button></div></td><td class="py-3 pr-4">${c.sensitive ? "Mandatory Sensitive" : c.identity_hiding ? "Identity Hidden" : "No"}</td><td class="py-3">${c.auto_resolution_allowed && !c.sensitive ? "Allowed (Conf ≥ 0.78)" : "Strictly Blocked"}</td></tr>`;
        }).join("");
        qsa("[data-cat-sla-save]", tb).forEach((btn) => {
          const cid = btn.dataset.catSlaSave;
          const inp = tb.querySelector(`[data-cat-sla-input="${CSS.escape(cid)}"]`);
          const saveCatSla = async () => {
            const daysVal = parseInt(inp?.value || "", 10);
            if (!Number.isFinite(daysVal) || daysVal < 1 || daysVal > 90) {
              return toast("Enter valid SLA days (1–90).", "warn");
            }
            btn.disabled = true;
            try {
              const r = await api(`/api/v1/policy/live/categories/${encodeURIComponent(cid)}/sla`, {
                method: "PATCH",
                body: JSON.stringify({ sla_days: daysVal, reevaluate_open_cases: true })
              });
              toast(`Category ${cid} SLA updated to ${daysVal} day(s) live (${Number(r.affected_open_cases || 0)} open case(s) synced)!`, "success");
              loadPolicyTable();
            } catch (e) {
              toast(e.message, "error");
              btn.disabled = false;
            }
          };
          btn.addEventListener("click", saveCatSla);
          inp?.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); saveCatSla(); } });
        });
      } catch (err) { toast(err.message, "error"); }
    };
    window.__nnReloadPolicyTable = loadPolicyTable;
    await loadPolicyTable();
  }

  async function initOfficerSettings() {
    hydrateOfficerSidebar("/officer/login");
    const off = CTX.officer || {};
    const nameEl = document.getElementById("settings-officer-name");
    const deptEl = document.getElementById("settings-officer-dept");
    const hookEl = document.getElementById("settings-webhook-url");
    const slaCb = document.getElementById("settings-pref-sla");
    const saveBtn = document.getElementById("settings-save-btn");

    if (nameEl && off.full_name) nameEl.value = off.full_name;
    try {
      const [depts, n8n] = await Promise.all([api("/api/departments"), api("/api/v1/webhooks/n8n-executions")]);
      if (deptEl && depts.items) {
        deptEl.innerHTML = depts.items.map((d) => `<option value="${esc(d.department_id)}" ${d.department_id === off.department_id ? "selected" : ""}>${esc(d.department_id)} • ${esc(d.department_name)}</option>`).join("");
      }
      if (hookEl && n8n.webhook_target && !String(n8n.webhook_target).startsWith("mock://")) {
        hookEl.value = n8n.webhook_target;
      }
    } catch {}

    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_SETTINGS_PREFS) || "{}");
      if (hookEl && saved.webhook_url && !hookEl.value) hookEl.value = saved.webhook_url;
      if (slaCb && typeof saved.sla_notify === "boolean") slaCb.checked = saved.sla_notify;
    } catch {}

    saveBtn?.addEventListener("click", () => {
      localStorage.setItem(STORAGE_SETTINGS_PREFS, JSON.stringify({
        webhook_url: hookEl?.value.trim() || "",
        sla_notify: Boolean(slaCb?.checked)
      }));
      toast("Notification preferences saved.", "success");
    });
  }

  // --- Field Worker Pages (12 - 18) Integrated Live with Officer Dashboard ---

  function initFieldLogin() {
    const form = document.getElementById("worker-login-form") || qs("main form");
    const errBox = document.getElementById("worker-login-error");
    const subBtn = document.getElementById("worker-login-submit") || qs('button[type="submit"]', form);
    qsa("[data-toggle-pw]").forEach((btn) => {
      if (btn.dataset.nnPwBound) return;
      btn.dataset.nnPwBound = "1";
      btn.addEventListener("click", () => {
        const tgt = document.getElementById(btn.dataset.togglePw);
        if (!tgt) return;
        const show = tgt.type === "password";
        tgt.type = show ? "text" : "password";
        const ic = qs(".material-symbols-outlined", btn);
        if (ic) ic.textContent = show ? "visibility_off" : "visibility";
      });
    });
    form?.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (errBox) { errBox.classList.add("hidden"); errBox.textContent = ""; }
      if (subBtn) subBtn.disabled = true;
      try {
        const idVal = (document.getElementById("worker-login-id") || qs('input[type="text"], input[type="email"]', form))?.value.trim() || "";
        const pwVal = (document.getElementById("worker-login-password") || qs('input[type="password"]', form))?.value.trim() || "";
        const res = await api("/api/v1/auth/login", { method: "POST", body: JSON.stringify({ email: idVal, password: pwVal }) });
        location.href = res.redirect || "/field";
      } catch (err) {
        if (errBox) { errBox.textContent = err.message; errBox.classList.remove("hidden"); }
        toast(err.message, "error");
      } finally {
        if (subBtn) subBtn.disabled = false;
      }
    });
  }

  async function initFieldDashboard() {
    hydrateOfficerSidebar("/field/login");
    const ordersBox = document.getElementById("fw-live-orders");
    async function load() {
      try {
        const data = await api("/api/v1/field/work-orders?limit=25");
        const k = data.kpis || {};
        const setK = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.textContent = String(v); };
        setK("kpi-assigned", k.total);
        setK("kpi-pending", k.assigned);
        setK("kpi-progress", k.active);
        setK("kpi-completed", k.completed);
        setK("kpi-urgent", k.high_sla_risk);

        const items = data.items || [];
        if (ordersBox) {
          ordersBox.innerHTML = items.slice(0, 6).map((wo) => {
            const pHref = `/field/progress?id=${encodeURIComponent(wo.grievance_id)}&wo=${encodeURIComponent(wo.work_order_id)}`;
            const dHref = `/field/orders/${encodeURIComponent(wo.grievance_id)}?wo=${encodeURIComponent(wo.work_order_id)}`;
            const eHref = `/field/evidence?id=${encodeURIComponent(wo.grievance_id)}&wo=${encodeURIComponent(wo.work_order_id)}`;
            const fwDue = wo.sla_due_at ? (() => { const dt = new Date(wo.sla_due_at); return Number.isNaN(dt.getTime()) ? "" : " • Due " + dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short" }); })() : "";
            const fwDupBadge = Number(wo.duplicate_count || 0) > 0
              ? `<span class="px-2.5 py-0.5 rounded-full font-mono text-[11px] font-bold bg-sky-500/20 text-sky-800 dark:text-sky-200 border border-sky-500/45">+${Number(wo.duplicate_count)} Duplicate${Number(wo.duplicate_count) === 1 ? "" : "s"} • ${Number(wo.cluster_total_count || 1)} Citizens Synced</span>`
              : "";
            return `<article class="bg-surface-card border ${wo.sla_risk_label === "HIGH" ? "border-urgent" : "border-outline"} rounded-2xl p-5 flex flex-col gap-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div><span class="font-mono text-label-sm text-on-primary-container">${esc(wo.work_order_id)} • ${esc(wo.grievance_id)} • ${esc(wo.broad_location_taluka)}${wo.broad_location_locality && wo.broad_location_locality !== "PROTECTED" ? " • " + esc(wo.broad_location_locality) : ""} • SLA ${Number(wo.sla_days || 5)}d${esc(fwDue)}</span>
                <h2 class="font-headline text-title-md text-on-surface">${esc(wo.subcategory || wo.category)}</h2></div>
                <div class="flex flex-wrap items-center gap-1.5">${fwDupBadge}<span class="px-3 py-1 rounded-full font-label text-label-sm ${pillClass(wo.work_status)}">${esc(workStatusLabel(wo.work_status))}</span></div>
              </div>
              <p class="text-body-md text-on-surface-variant">${esc(wo.field_notes || wo.ai_summary || "")}</p>
              <div class="flex flex-wrap items-center gap-2.5">
                <a href="${dHref}" class="px-4 py-2 rounded-xl border border-outline-strong bg-surface text-label-lg text-on-surface">Open Details</a>
                <a href="${pHref}" class="px-4 py-2 rounded-xl bg-primary text-on-primary font-label text-label-lg">Update Progress</a>
                <a href="${eHref}" class="px-4 py-2 rounded-xl border border-outline bg-surface text-label-lg text-on-surface">Upload Proof</a>
              </div>
            </article>`;
          }).join("") || `<div class="p-6 rounded-2xl bg-surface-card border border-outline text-body-md text-on-surface-variant">No active work orders assigned yet. Dispatched officer work orders will appear here automatically.</div>`;
        }
        if (getLang() !== "en") translateAllDom(getLang());
      } catch (err) { toast(err.message, "error"); }
    }
    await load();
    connectWorkOrderStream((evType, data) => {
      load();
      if (evType === "work_order_dispatched") toast(`New work order ${data.work_order_id || ""} assigned by Officer!`, "info");
    });
  }

  async function initFieldOrders() {
    hydrateOfficerSidebar("/field/login");
    const listBox = document.getElementById("fw-orders-list");
    const searchIn = document.getElementById("fw-orders-search");
    let statusFilter = "ALL", deb = null;

    async function load() {
      try {
        const q = searchIn?.value.trim() || "";
        const url = `/api/v1/field/work-orders?work_status=${encodeURIComponent(statusFilter)}${q ? `&q=${encodeURIComponent(q)}` : ""}`;
        const data = await api(url);
        if (listBox) {
          listBox.innerHTML = (data.items || []).map((wo) => {
            const woDue = wo.sla_due_at ? (() => { const dt = new Date(wo.sla_due_at); return Number.isNaN(dt.getTime()) ? "" : " • Due " + dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short" }); })() : "";
            const woDupBadge = Number(wo.duplicate_count || 0) > 0
              ? `<span class="px-2.5 py-0.5 rounded-full font-mono text-[11px] font-bold bg-sky-500/20 text-sky-800 dark:text-sky-200 border border-sky-500/45">+${Number(wo.duplicate_count)} Dup • ${Number(wo.cluster_total_count || 1)} Citizens</span>`
              : "";
            return `
            <article class="wo-row bg-surface-card border ${wo.sla_risk_label === "HIGH" ? "border-urgent" : "border-outline"} rounded-2xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div class="flex flex-col gap-1">
                <div class="flex items-center gap-2 flex-wrap">
                  <span class="font-mono text-title-md text-on-surface">${esc(wo.grievance_id)}</span>
                  <span class="font-mono text-label-sm text-on-surface-variant">${esc(wo.work_order_id)}</span>
                  <span class="px-2.5 py-0.5 rounded-full font-label text-label-sm ${priorityClass(wo.priority)}">${esc(wo.priority || "MEDIUM")}</span>
                  <span class="px-2.5 py-0.5 rounded-full font-mono text-label-sm bg-surface-variant text-on-surface">SLA ${Number(wo.sla_days || 5)}d${esc(woDue)}</span>
                  ${woDupBadge}
                  <span class="px-2.5 py-0.5 rounded-full font-mono text-label-sm ${pillClass(wo.work_status)}">${esc(workStatusLabel(wo.work_status))}</span>
                </div>
                <h2 class="font-title text-title-md text-on-surface">${esc(wo.subcategory || wo.category)}</h2>
                <p class="text-body-md text-on-surface-variant">${esc(wo.broad_location_taluka)}${wo.broad_location_locality && wo.broad_location_locality !== "PROTECTED" ? " • " + esc(wo.broad_location_locality) : ""}</p>
              </div>
              <div class="flex flex-wrap items-center gap-2 shrink-0">
                <a href="/field/orders/${encodeURIComponent(wo.grievance_id)}?wo=${encodeURIComponent(wo.work_order_id)}" class="px-4 py-2 rounded-xl border border-outline-strong bg-surface text-label-lg text-on-surface">Details</a>
                <a href="/field/progress?id=${encodeURIComponent(wo.grievance_id)}&wo=${encodeURIComponent(wo.work_order_id)}" class="px-4 py-2 rounded-xl bg-primary text-on-primary font-label text-label-lg">Update Status</a>
              </div>
            </article>`;
          }).join("") || `<div class="p-6 rounded-2xl bg-surface-card border border-outline text-body-md text-on-surface-variant">No assigned work orders match this filter.</div>`;
        }
        if (getLang() !== "en") translateAllDom(getLang());
      } catch (err) { toast(err.message, "error"); }
    }

    qsa(".fw-filter-btn").forEach((btn) => btn.addEventListener("click", () => {
      statusFilter = btn.dataset.woFilter || "ALL";
      qsa(".fw-filter-btn").forEach((b) => b.classList.remove("bg-surface-card", "text-on-surface"));
      btn.classList.add("bg-surface-card", "text-on-surface");
      load();
    }));
    searchIn?.addEventListener("input", () => { clearTimeout(deb); deb = setTimeout(load, 250); });
    await load();
    connectWorkOrderStream(() => load());
  }

  async function resolveSelectedWorkOrder() {
    const params = new URLSearchParams(location.search);
    const gidParam = (CTX.grievance_id || params.get("id") || "").trim().toUpperCase();
    const woParam = (params.get("wo") || localStorage.getItem(STORAGE_ACTIVE_WO) || "").trim();
    const data = await api("/api/v1/field/work-orders?limit=60");
    const items = data.items || [];
    const match = items.find((w) => (woParam && w.work_order_id === woParam) || (gidParam && w.grievance_id === gidParam)) || items[0] || null;
    if (match) {
      localStorage.setItem(STORAGE_ACTIVE_GID, match.grievance_id);
      localStorage.setItem(STORAGE_ACTIVE_WO, match.work_order_id);
    }
    return { items, match };
  }

  async function initFieldOrderDetail() {
    hydrateOfficerSidebar("/field/login");
    try {
      const { match } = await resolveSelectedWorkOrder();
      if (!match) return toast("No work orders currently assigned.", "info");
      const setEl = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.textContent = String(v); };
      setEl("fw-wo-meta", `${match.grievance_id} • ${match.work_order_id} • ${match.department_id}`);
      setEl("fw-wo-title", match.subcategory || match.category || "Assigned Task");
      setEl("fw-wo-desc", match.ai_summary || "See instructions below.");
      setEl("fw-wo-notes", match.field_notes || "Follow standard SLA protocol and upload after-repair photo proof.");
      const locStr = `${match.broad_location_taluka || "Nanded"} Taluka${match.broad_location_locality && match.broad_location_locality !== "PROTECTED" ? " • " + match.broad_location_locality : ""}`;
      setEl("fw-wo-location", locStr);
      const dueStr = match.sla_due_at ? (() => { const dt = new Date(match.sla_due_at); return Number.isNaN(dt.getTime()) ? "" : " • Due " + dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }); })() : "";
      setEl("fw-wo-sla", `SLA Window: ${match.sla_days || 5} day(s)${dueStr} • Risk: ${match.sla_risk_label || "NORMAL"}`);
      const st = document.getElementById("fw-wo-status-badge");
      if (st) { st.textContent = workStatusLabel(match.work_status); st.className = `px-3 py-1 rounded-full font-mono text-label-sm ${pillClass(match.work_status)}`; }
      const pLink = document.getElementById("fw-wo-progress-link");
      if (pLink) pLink.href = `/field/progress?id=${encodeURIComponent(match.grievance_id)}&wo=${encodeURIComponent(match.work_order_id)}`;
      const eLink = document.getElementById("fw-wo-evidence-link");
      if (eLink) eLink.href = `/field/evidence?id=${encodeURIComponent(match.grievance_id)}&wo=${encodeURIComponent(match.work_order_id)}`;
      const photoBox = document.getElementById("fw-wo-photo-box");
      if (photoBox) {
        const atts = Array.isArray(match.attachment_keys) ? match.attachment_keys : [];
        const feList = Array.isArray(match.field_evidence) ? match.field_evidence : [];
        const feByKey = {};
        feList.forEach((item) => { if (item && item.key) feByKey[item.key] = item; });
        const allMedia = Array.from(new Set([...atts.map((x) => String(x)), ...feList.map((x) => String(x?.key || "")).filter(Boolean)]));
        photoBox.innerHTML = allMedia.length
          ? `<div class="grid grid-cols-2 gap-3">${allMedia.map((k, i) => {
              const fe = feByKey[k];
              const isField = Boolean(fe) || k.startsWith("field_") || k.startsWith("after_");
              const lbl = isField ? `Field Worker Site Proof${fe?.worker_name ? ` (${fe.worker_name})` : ""}` : `Citizen Upload #${i + 1}`;
              return `<div class="flex flex-col gap-1"><span class="text-[11px] font-label ${isField ? "text-emerald-700 dark:text-emerald-300" : "text-primary"}">${esc(lbl)}</span>${renderEvidenceMediaHtml(k, lbl, "w-full h-40 object-cover rounded-xl border border-outline")}</div>`;
            }).join("")}</div>`
          : `<p class="text-label-sm text-on-surface-variant">No photos or videos uploaded yet for this grievance.</p>`;
        hydrateGeoTagBadges(photoBox);
      }
      if (getLang() !== "en") translateAllDom(getLang());
    } catch (err) { toast(err.message, "error"); }
  }

  async function initFieldProgress() {
    hydrateOfficerSidebar("/field/login");
    const sel = document.getElementById("fw-wo-selector");
    const pill = document.getElementById("current-stage-pill");
    const notesEl = document.getElementById("fw-progress-notes");
    let currentWo = null;

    function syncDisplay(wo) {
      currentWo = wo;
      if (!wo) return;
      localStorage.setItem(STORAGE_ACTIVE_WO, wo.work_order_id);
      localStorage.setItem(STORAGE_ACTIVE_GID, wo.grievance_id);
      const meta = document.getElementById("fw-prog-meta");
      if (meta) {
        const pDue = wo.sla_due_at ? (() => { const dt = new Date(wo.sla_due_at); return Number.isNaN(dt.getTime()) ? "" : " • Due " + dt.toLocaleDateString("en-IN", { day: "2-digit", month: "short" }); })() : "";
        meta.textContent = `${wo.work_order_id} • ${wo.grievance_id} • SLA ${Number(wo.sla_days || 5)}d${pDue} • LIVE OFFICER & CITIZEN SYNC`;
      }
      if (pill) {
        pill.textContent = `${workStatusLabel(wo.work_status)} • Synced`;
        pill.className = `px-3.5 py-1 rounded-full font-mono text-label-lg ${pillClass(wo.work_status)}`;
      }
      const offL = document.getElementById("fw-verify-officer-link");
      if (offL) offL.href = `/officer/cases/${encodeURIComponent(wo.grievance_id)}`;
      const evL = document.getElementById("fw-next-evidence-link");
      if (evL) evL.href = `/field/evidence?id=${encodeURIComponent(wo.grievance_id)}&wo=${encodeURIComponent(wo.work_order_id)}`;
    }

    try {
      const { items, match } = await resolveSelectedWorkOrder();
      if (sel) {
        sel.innerHTML = items.map((w) => `<option value="${esc(w.work_order_id)}" ${match && w.work_order_id === match.work_order_id ? "selected" : ""}>${esc(w.work_order_id)} (${esc(w.grievance_id)} • ${esc(w.subcategory || w.category)})</option>`).join("");
        sel.addEventListener("change", () => {
          const picked = items.find((w) => w.work_order_id === sel.value);
          if (picked) syncDisplay(picked);
        });
      }
      if (match) syncDisplay(match);

      qsa("[data-stage]").forEach((btn) => btn.addEventListener("click", async () => {
        if (!currentWo) return toast("No work order selected.", "warn");
        const nextStage = btn.dataset.stage;
        try {
          const updated = await api(`/api/v1/field/work-orders/${encodeURIComponent(currentWo.work_order_id)}/status`, {
            method: "PATCH",
            body: JSON.stringify({ work_status: nextStage, field_notes: notesEl?.value.trim() || undefined })
          });
          currentWo.work_status = updated.work_status;
          syncDisplay(currentWo);
          toast(`Status synced live: ${workStatusLabel(updated.work_status)}`, "success");
        } catch (err) { toast(err.message, "error"); }
      }));

      connectWorkOrderStream((_evType, data) => {
        if (currentWo && data.work_order_id === currentWo.work_order_id && data.work_status) {
          currentWo.work_status = data.work_status;
          syncDisplay(currentWo);
        }
      });
    } catch (err) { toast(err.message, "error"); }
  }

  async function initFieldEvidence() {
    hydrateOfficerSidebar("/field/login");
    const sel = document.getElementById("fw-ev-wo-selector");
    const beforeBox = document.getElementById("fw-ev-before-box");
    const afterPrev = document.getElementById("fw-ev-after-preview");
    const fileIn = document.getElementById("fw-ev-after-input");
    const camBtn = document.getElementById("fw-ev-camera-btn");
    const notesEl = document.getElementById("fw-ev-notes");
    const completeCheck = document.getElementById("fw-ev-complete-check");
    const submitBtn = document.getElementById("fw-ev-submit-btn");
    let currentWo = null;
    let stagedFiles = [];
    let capturedGeoItems = [];

    function renderAfterPreviews() {
      if (!afterPrev) return;
      const cards = [];
      stagedFiles.forEach((f, idx) => {
        const url = URL.createObjectURL(f);
        const isVid = String(f.type || "").startsWith("video/");
        const media = isVid
          ? `<video src="${url}" controls class="w-full h-32 object-cover rounded-lg border border-outline bg-black"></video>`
          : `<img src="${url}" alt="Selected site photo" class="w-full h-32 object-cover rounded-lg border border-outline">`;
        cards.push(`<div class="relative flex flex-col gap-1">${media}<button type="button" data-rm-staged="${idx}" class="text-[11px] text-urgent underline self-end">Remove</button></div>`);
      });
      capturedGeoItems.forEach((item, idx) => {
        cards.push(`<div class="flex flex-col gap-1">${renderEvidenceMediaHtml(item.key, "Geo-tagged field photo", "w-full h-32 object-cover rounded-lg border border-emerald-500/40")}<button type="button" data-rm-geo="${idx}" class="text-[11px] text-urgent underline self-end">Remove</button></div>`);
      });
      const existingFe = Array.isArray(currentWo?.field_evidence) ? currentWo.field_evidence : [];
      existingFe.forEach((fe) => {
        if (!fe?.key) return;
        cards.push(`<div class="flex flex-col gap-1"><span class="text-[10px] font-label text-emerald-600 dark:text-emerald-300">Already Sent to Citizen</span>${renderEvidenceMediaHtml(fe.key, "Direct citizen field photo", "w-full h-32 object-cover rounded-lg border border-emerald-500/40")}</div>`);
      });
      afterPrev.innerHTML = cards.length
        ? `<div class="w-full grid grid-cols-2 gap-2">${cards.join("")}</div>`
        : `<span class="text-label-sm text-on-surface-variant">No field images attached yet</span>`;
      hydrateGeoTagBadges(afterPrev);
      qsa("[data-rm-staged]", afterPrev).forEach((b) => b.addEventListener("click", () => {
        stagedFiles.splice(Number(b.dataset.rmStaged), 1);
        renderAfterPreviews();
      }));
      qsa("[data-rm-geo]", afterPrev).forEach((b) => b.addEventListener("click", () => {
        capturedGeoItems.splice(Number(b.dataset.rmGeo), 1);
        renderAfterPreviews();
      }));
    }

    function syncWo(wo) {
      currentWo = wo;
      if (!wo) return;
      const meta = document.getElementById("fw-ev-meta");
      if (meta) meta.textContent = `${wo.grievance_id} • ${wo.work_order_id} • DIRECT TO CITIZEN GRIEVANCE`;
      if (beforeBox) {
        const citizenAtts = (wo.attachment_keys || []).filter((k) => !String(k).startsWith("after_") && !String(k).startsWith("field_"));
        beforeBox.innerHTML = citizenAtts.length
          ? `<div class="w-full grid grid-cols-2 gap-2">${citizenAtts.map((k, i) => `<div class="flex flex-col gap-1">${renderEvidenceMediaHtml(k, `Citizen Evidence #${i + 1}`, "w-full h-32 object-cover rounded-lg border border-outline")}</div>`).join("")}</div>`
          : `<span class="text-label-sm text-on-surface-variant">No citizen before-photo or video uploaded yet</span>`;
        hydrateGeoTagBadges(beforeBox);
      }
      if (notesEl && wo.field_notes && !notesEl.value) notesEl.value = wo.field_notes;
      renderAfterPreviews();
    }

    try {
      const { items, match } = await resolveSelectedWorkOrder();
      if (sel) {
        sel.innerHTML = items.map((w) => `<option value="${esc(w.work_order_id)}" ${match && w.work_order_id === match.work_order_id ? "selected" : ""}>${esc(w.work_order_id)} (${esc(w.grievance_id)})</option>`).join("");
        sel.addEventListener("change", () => syncWo(items.find((w) => w.work_order_id === sel.value)));
      }
      if (match) syncWo(match);

      fileIn?.addEventListener("change", () => {
        const chosen = Array.from(fileIn.files || []);
        if (!chosen.length) return;
        stagedFiles.push(...chosen);
        fileIn.value = "";
        renderAfterPreviews();
      });

      if (camBtn && !camBtn.dataset.nnCamBound) {
        camBtn.dataset.nnCamBound = "1";
        camBtn.addEventListener("click", (e) => {
          e.preventDefault();
          e.stopPropagation();
          if (!window.NewNivaranGeoCamera?.open) return toast("Geo-Tagged Camera module is loading — try again.", "warn");
          window.NewNivaranGeoCamera.open({
          taluka: currentWo?.broad_location_taluka || "Nanded",
          ward: currentWo?.broad_location_locality && currentWo.broad_location_locality !== "PROTECTED" ? currentWo.broad_location_locality : "",
          onCapture: async (file, geoTag) => {
            const fd = new FormData();
            fd.append("file", file);
            if (geoTag) {
              if (geoTag.latitude != null) fd.append("latitude", String(geoTag.latitude));
              if (geoTag.longitude != null) fd.append("longitude", String(geoTag.longitude));
              if (geoTag.accuracy_m != null) fd.append("accuracy_m", String(geoTag.accuracy_m));
              if (geoTag.captured_at) fd.append("captured_at", String(geoTag.captured_at));
              if (geoTag.location_label) fd.append("location_label", String(geoTag.location_label));
              fd.append("source", geoTag.source || "geo_camera");
            }
            try {
              const up = await api("/api/v1/uploads/media", { method: "POST", body: fd });
              capturedGeoItems.push({ key: up.attachment_key, geoTag: up.geo_tag || geoTag || null });
              renderAfterPreviews();
              toast("Geo-tagged photo ready to send directly to citizen grievance.", "success");
            } catch (err) { toast(err.message, "error"); }
          }
        });
        });
      }

      submitBtn?.addEventListener("click", async () => {
        if (!currentWo) return toast("Select a work order first.", "warn");
        if (!stagedFiles.length && !capturedGeoItems.length) {
          return toast("Please choose or capture at least one site photo to send directly to the citizen.", "warn");
        }
        try {
          submitBtn.disabled = true;
          const fd = new FormData();
          stagedFiles.forEach((f) => fd.append("files", f));
          if (capturedGeoItems.length) {
            fd.append("attachment_keys_json", JSON.stringify(capturedGeoItems.map((c) => c.key)));
          }
          fd.append("notes", notesEl?.value.trim() || "");
          fd.append("mark_completed", completeCheck?.checked ? "true" : "false");

          const res = await api(`/api/v1/field/work-orders/${encodeURIComponent(currentWo.work_order_id)}/evidence`, {
            method: "POST",
            body: fd
          });
          stagedFiles = [];
          capturedGeoItems = [];
          toast(`${(res.uploaded_keys || []).length || 1} image(s) sent directly to citizen grievance ${currentWo.grievance_id}!`, "success");
          if (completeCheck?.checked) {
            location.href = "/field/history";
          } else {
            const refreshed = await resolveSelectedWorkOrder();
            if (refreshed.match) syncWo(refreshed.match);
            submitBtn.disabled = false;
          }
        } catch (err) {
          toast(err.message, "error");
          submitBtn.disabled = false;
        }
      });
    } catch (err) { toast(err.message, "error"); }
  }

  async function initFieldHistory() {
    hydrateOfficerSidebar("/field/login");
    const tb = document.getElementById("fw-history-tbody");
    const sub = document.getElementById("fw-history-sub");
    async function load() {
      try {
        const data = await api("/api/v1/field/work-orders?limit=80");
        if (sub && data.worker) sub.textContent = `Live work log for ${data.worker.full_name} (${data.worker.user_id})`;
        if (tb) {
          tb.innerHTML = (data.items || []).map((wo) => `
            <tr class="border-b border-outline">
              <td class="py-3 pr-4 font-mono text-label-sm"><a href="/field/orders/${encodeURIComponent(wo.grievance_id)}?wo=${encodeURIComponent(wo.work_order_id)}" class="underline">${esc(wo.work_order_id)}</a></td>
              <td class="py-3 pr-4 font-mono text-label-sm">${esc(wo.grievance_id)}</td>
              <td class="py-3 pr-4">${esc(wo.subcategory || wo.category)}</td>
              <td class="py-3 pr-4">${esc(wo.broad_location_taluka)}</td>
              <td class="py-3"><span class="px-2.5 py-0.5 rounded-full text-label-sm ${pillClass(wo.work_status)}">${esc(workStatusLabel(wo.work_status))}</span></td>
            </tr>`).join("") || `<tr><td colspan="5" class="py-4 text-on-surface-variant">No work history recorded yet.</td></tr>`;
        }
        if (getLang() !== "en") translateAllDom(getLang());
      } catch (err) { toast(err.message, "error"); }
    }
    await load();
    connectWorkOrderStream(() => load());
  }

  function resolveHandlerKey() {
    if (PAGE && !PAGE.match(/^\d/)) return PAGE;
    // Autonomous folder-to-handler matching if user drops or renames folders under Frontend/
    const p = location.pathname.toLowerCase();
    const s = `${PAGE} ${p}`.toLowerCase();
    if (s.includes("12_field_worker_login") || p === "/field/login") return "field_login";
    if (s.includes("13_field_worker_dashboard") || p === "/field" || p === "/field/dashboard") return "field_dashboard";
    if (s.includes("14_assigned_work_orders") || p === "/field/orders") return "field_orders";
    if (s.includes("15_work_order_details") || p.startsWith("/field/order")) return "field_order_detail";
    if (s.includes("16_work_progress") || p === "/field/progress") return "field_progress";
    if (s.includes("17_field_evidence_upload") || p === "/field/evidence") return "field_evidence";
    if (s.includes("18_field_work_history") || p === "/field/history") return "field_history";
    if (s.includes("00a")) return "intro";
    if (s.includes("00_citizen")) return "citizen_auth";
    if (s.includes("01_landing")) return "home";
    if (s.includes("02_")) return "submit";
    if (s.includes("02b")) return "submit_voice";
    if (s.includes("03b")) return "track_dispute";
    if (s.includes("03c")) return "track_rate";
    if (s.includes("03_")) return "track";
    if (s.includes("04_")) return "officer_login";
    if (s.includes("05_")) return "officer_queue";
    if (s.includes("06b")) return "officer_unmask";
    if (s.includes("06c")) return "officer_work_order";
    if (s.includes("06_")) return "officer_case_detail";
    if (s.includes("07b")) return "officer_radar_dispatch";
    if (s.includes("07_")) return "officer_radar";
    if (s.includes("08b")) return "officer_policy";
    if (s.includes("08_")) return "officer_analytics";
    if (s.includes("09_")) return "citizen_grievances";
    if (s.includes("10_")) return "transparency";
    if (s.includes("11_")) return "officer_settings";
    if (s.includes("19_") || p === "/profile") return "citizen_profile";
    return PAGE;
  }

  /* ============================================================================
   * Cool Button Physics, Radial Ripple & Morphing Animated SVG Icons Everywhere
   * ============================================================================ */
  const _MORPH_SVGS = {
    arrow_back: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-back"><line class="nn-arrow-streak" x1="19" y1="12" x2="10" y2="12" opacity="0"/><g class="nn-arrow-fly"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/></g></svg>`,
    home: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-home"><path class="nn-home-roof" d="M3 10.5L12 3l9 7.5"/><path d="M5 10v9.5a1.5 1.5 0 0 0 1.5 1.5h11a1.5 1.5 0 0 0 1.5-1.5V10"/><rect class="nn-door-glow" x="9.5" y="13" width="5" height="8" rx="0.6" fill="#FDE68A" stroke="none"/><g class="nn-door-leaf"><rect x="9.5" y="13" width="5" height="8" rx="0.6" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.7"/><circle cx="13.3" cy="17" r="0.65" fill="currentColor" stroke="none"/></g></svg>`,
    arrow_forward: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-fwd"><g class="nn-fwd-fly"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></g></svg>`,
    search: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-search"><g class="nn-mini-lens"><circle cx="10.5" cy="10.5" r="6.5"/><line x1="15.3" y1="15.3" x2="20.5" y2="20.5"/><path d="M7.5 8.5a3.5 3.5 0 0 1 3-1.5" stroke-width="1.4" opacity="0.7"/></g></svg>`,
    timeline: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-search"><g class="nn-mini-lens"><circle cx="10.5" cy="10.5" r="6.2"/><path d="M8.5 10.5l1.5 1.5 3-3" stroke-width="1.7"/><line x1="15.2" y1="15.2" x2="20.5" y2="20.5"/></g></svg>`,
    mic: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-mic"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M6 11a6 6 0 0 0 12 0"/><line x1="12" y1="17" x2="12" y2="21"/><path class="nn-mic-wave" d="M3.5 9.5a8.5 8.5 0 0 0 0 4" stroke-width="1.6"/><path class="nn-mic-wave" d="M20.5 9.5a8.5 8.5 0 0 1 0 4" stroke-width="1.6"/></svg>`,
    record_voice_over: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-mic"><circle cx="9" cy="8.5" r="3.5"/><path d="M3 19.5c0-3 2.7-4.8 6-4.8s6 1.8 6 4.8"/><path class="nn-mic-wave" d="M16.5 7.5a4 4 0 0 1 0 4"/><path class="nn-mic-wave" d="M19.5 5.5a7 7 0 0 1 0 8"/></svg>`,
    photo_camera: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-cam"><path d="M4 8.5h3l1.6-2.5h6.8L17 8.5h3a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2z"/><circle class="nn-cam-lens" cx="12" cy="14" r="3.5"/><circle class="nn-cam-flash" cx="12" cy="14" r="6" stroke="#FDE68A" stroke-width="1.8"/></svg>`,
    send: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-send"><g class="nn-send-plane"><path d="M22 2L11 13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></g></svg>`,
    add: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-add"><g class="nn-plus-arm"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></g></svg>`,
    replay: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-replay"><g class="nn-replay-arc"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><polyline points="3 3 3 8 8 8"/></g></svg>`,
    person: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-person"><circle class="nn-person-head" cx="12" cy="8" r="4"/><path d="M4.5 20c0-3.5 3.4-5.5 7.5-5.5s7.5 2 7.5 5.5"/></svg>`,
    person_add: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-person"><circle class="nn-person-head" cx="10" cy="8" r="3.8"/><path d="M3.5 20c0-3.2 2.9-5.2 6.5-5.2s6.5 2 6.5 5.2"/><line x1="19" y1="8" x2="19" y2="14"/><line x1="16" y1="11" x2="22" y2="11"/></svg>`,
    verified_user: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-shield"><path d="M12 2.8l7 3v5.4c0 4.8-3 8.9-7 10-4-1.1-7-5.2-7-10V5.8l7-3z"/><polyline class="nn-shield-check" points="9 12.2 11.2 14.4 15.5 9.8"/></svg>`,
    admin_panel_settings: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-shield"><path d="M12 2.8l7 3v5.4c0 4.8-3 8.9-7 10-4-1.1-7-5.2-7-10V5.8l7-3z"/><circle class="nn-shield-check" cx="12" cy="11.5" r="2.6"/></svg>`,
    volume_up: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-vol"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path class="nn-vol-arc" d="M15.5 8.5a5 5 0 0 1 0 7"/><path class="nn-vol-arc" d="M18.8 5.8a9 9 0 0 1 0 12.4"/></svg>`,
    description: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-fwd"><g class="nn-fwd-fly"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></g></svg>`,
    task_alt: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-shield"><circle cx="12" cy="12" r="9"/><polyline class="nn-shield-check" points="8.5 12.5 11 15 15.8 9.5"/></svg>`,
    lock: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-lock"><rect x="4" y="11" width="16" height="10" rx="2"/><path class="nn-lock-shackle" d="M8 11V7a4 4 0 0 1 8 0v4"/><circle cx="12" cy="16" r="1.2" fill="currentColor"/></svg>`,
    chevron_left: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-back"><polyline class="nn-arrow-fly" points="15 18 9 12 15 6"/></svg>`,
    chevron_right: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-fwd"><polyline class="nn-fwd-fly" points="9 18 15 12 9 6"/></svg>`,
    pause: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" class="nn-anim-svg nn-svg-vol"><line class="nn-vol-arc" x1="9" y1="5" x2="9" y2="19"/><line class="nn-vol-arc" x1="15" y1="5" x2="15" y2="19"/></svg>`,
    menu: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" class="nn-anim-svg nn-svg-menu"><line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/></svg>`,
    chat: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-chat"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`,
    settings: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-spin-hover"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.77 1.05 1.4 1.15H21a2 2 0 0 1 0 4h-.09c-.66.1-1.2.55-1.51 1.85z"/></svg>`,
    light_mode: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" class="nn-anim-svg nn-svg-spin-hover"><circle cx="12" cy="12" r="4"/><line x1="12" y1="2" x2="12" y2="5"/><line x1="12" y1="19" x2="12" y2="22"/><line x1="4.93" y1="4.93" x2="7.05" y2="7.05"/><line x1="16.95" y1="16.95" x2="19.07" y2="19.07"/><line x1="2" y1="12" x2="5" y2="12"/><line x1="19" y1="12" x2="22" y2="12"/><line x1="4.93" y1="19.07" x2="7.05" y2="16.95"/><line x1="16.95" y1="7.05" x2="19.07" y2="4.93"/></svg>`,
    dark_mode: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="nn-anim-svg nn-svg-spin-hover"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`
  };

  function upgradeAnimatedIconsIn(root = document) {
    qsa(".material-symbols-outlined", root).forEach((el) => {
      if (el.dataset.nnMorphed) return;
      const iconName = (el.textContent || "").trim().toLowerCase();
      const svgHtml = _MORPH_SVGS[iconName];
      if (!svgHtml) return;
      el.dataset.nnMorphed = iconName;
      el.classList.add("nn-morph-host");
      el.innerHTML = svgHtml;

      const hostCtrl = el.closest("button, a, [role='button']");
      if (hostCtrl) {
        hostCtrl.classList.add("nn-fx-btn");
        if (iconName === "arrow_back" || iconName === "arrow_forward" || iconName === "send") {
          hostCtrl.classList.add("nn-has-fly-icon");
        }
      }
    });

    qsa("button, a[class*='rounded'], a[class*='btn'], .lang-btn", root).forEach((btn) => {
      if (btn.dataset.nnFxBound) return;
      btn.dataset.nnFxBound = "1";
      btn.classList.add("nn-fx-btn");
      if (!btn.classList.contains("nn-has-fly-icon") && (btn.className.includes("bg-primary") || btn.className.includes("bg-dark-slate") || btn.className.includes("nn-dept-card"))) {
        btn.classList.add("nn-fx-sheen");
      }
    });
  }

  function spawnClickRipple(el, evt) {
    if (!el || el.classList.contains("nn-has-fly-icon")) return;
    const rect = el.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const size = Math.max(rect.width, rect.height) * 0.9;
    const cx = evt && evt.clientX ? (evt.clientX - rect.left) : rect.width * 0.5;
    const cy = evt && evt.clientY ? (evt.clientY - rect.top) : rect.height * 0.5;
    const ripple = document.createElement("span");
    ripple.className = "nn-click-ripple";
    ripple.style.width = `${size}px`;
    ripple.style.height = `${size}px`;
    ripple.style.left = `${cx - size * 0.5}px`;
    ripple.style.top = `${cy - size * 0.5}px`;
    el.appendChild(ripple);
    setTimeout(() => ripple.remove(), 500);
  }

  function initCoolButtonAnimations() {
    if (window._nnCoolBtnsReady) return;
    window._nnCoolBtnsReady = true;
    upgradeAnimatedIconsIn(document);

    const morphObs = new MutationObserver((muts) => {
      for (const m of muts) {
        if (m.addedNodes && m.addedNodes.length) {
          m.addedNodes.forEach((n) => {
            if (n.nodeType === 1) upgradeAnimatedIconsIn(n);
          });
        }
      }
    });
    morphObs.observe(document.body, { childList: true, subtree: true });

    // Capture phase lets Back / Home morph animations visibly play out before navigation
    document.addEventListener("click", (e) => {
      const target = e.target?.closest?.("button, a[class*='rounded'], a[class*='btn'], .lang-btn, .nn-niva-mode-btn, .nn-niva-chip, a[href], [role='button']");
      if (!target || target.disabled) return;

      target.classList.remove("is-firing");
      void target.offsetWidth;
      target.classList.add("is-firing");
      spawnClickRipple(target, e);
      setTimeout(() => target.classList.remove("is-firing"), 420);

      // Animate hover/click ripples visually without blocking other click handlers
      if (!e.isTrusted || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || target.dataset.nnBypassDelay === "1") {
        return;
      }

      const hasBackIcon = Boolean(qs(".nn-svg-back", target));
      const hasHomeIcon = Boolean(qs(".nn-svg-home", target));
      const inlineOnclick = target.getAttribute("onclick") || "";

      if (hasBackIcon && inlineOnclick.includes("history.back")) {
        return;
      }

      if (target.tagName === "A" && target.href && !target.href.startsWith("javascript:") && target.getAttribute("href") !== "#") {
        if (target.target && target.target !== "_self") return;
        const delayMs = hasHomeIcon ? 220 : hasBackIcon ? 180 : 0;
        if (delayMs > 0) {
          e.preventDefault();
          const dest = target.href;
          setTimeout(() => { window.location.href = dest; }, delayMs);
        }
      }
    }, false);
  }

  function initGlobalProfileMenu() {
    if (document.getElementById("nn-profile-menu-shell")) return;
    const handlerKey = resolveHandlerKey();
    const isStaffPortal =
      handlerKey.startsWith("officer_") ||
      handlerKey.startsWith("field_") ||
      location.pathname.startsWith("/officer") ||
      location.pathname.startsWith("/field");
    if (isStaffPortal) return;
    document.body.classList.add("nn-has-profile-menu");
    const isIntro = PAGE === "intro" || location.pathname === "/" || location.pathname === "/intro";
    const isCitizenAuth = PAGE === "citizen_auth" || location.pathname.startsWith("/citizen/auth") || location.pathname.startsWith("/citizen/login");
    if (isIntro || isCitizenAuth) return;

    // 1. Locate or build unified top-right action slot across ALL page layouts
    let targetHost =
      document.querySelector(".nn-top-right-slot") ||
      document.querySelector(".nn-desktop-top-right") ||
      document.getElementById("intro-top-session")?.parentElement ||
      null;

    if (!targetHost) {
      const hdr = qs("header");
      if (hdr) {
        const row =
          qs("#home-home-btn", hdr)?.parentElement ||
          qs(".ml-auto", hdr) ||
          qs(":scope > div > div:last-child", hdr) ||
          qs(":scope > div > div", hdr) ||
          qs(":scope > div", hdr) ||
          hdr;
        targetHost = row;
      }
    }

    if (!targetHost) {
      const mainEl = qs("main");
      if (mainEl) {
        const bar = document.createElement("div");
        bar.className = "nn-desktop-top-right w-full flex items-center justify-end gap-2";
        mainEl.prepend(bar);
        targetHost = bar;
      }
    }

    if (!targetHost) return;

    // 2. Ensure any existing Home button (except on Intro) lives inside the top-right corner before Profile Avatar
    const shell = document.createElement("div");
    shell.id = "nn-profile-menu-shell";
    shell.className = "relative inline-flex items-center shrink-0";

    if (!isIntro) {
      const existingHomeLinks = qsa('header a[aria-label="Home"], header a[title="Home"], .nn-top-nav-icons a[aria-label="Home"], .nn-top-nav-icons a[title="Home"], main a[aria-label="Home"], main a[title="Home"]');
      const rightSlot = targetHost.classList.contains("nn-top-right-slot") || targetHost.classList.contains("nn-desktop-top-right")
        ? targetHost
        : targetHost;
      if (existingHomeLinks.length) {
        const primaryHome = existingHomeLinks[0];
        if (primaryHome.parentElement !== rightSlot) {
          rightSlot.appendChild(primaryHome);
        }
      }
    }

    const menuToggleBtn = qs('[aria-label="Toggle menu"]', targetHost);
    if (menuToggleBtn && menuToggleBtn.parentElement === targetHost) {
      targetHost.insertBefore(shell, menuToggleBtn);
    } else {
      targetHost.appendChild(shell);
    }

    const curLang = getLang();
    const curTheme = localStorage.getItem(STORAGE_THEME) || "river";
    const initials = (name) => {
      const pts = String(name || "").trim().split(/\s+/).filter(Boolean);
      if (!pts.length) return "";
      if (pts.length === 1) return pts[0].slice(0, 2).toUpperCase();
      return (pts[0][0] + pts[pts.length - 1][0]).toUpperCase();
    };

    shell.innerHTML = `
      <button id="nn-profile-menu-btn" type="button" aria-haspopup="true" aria-expanded="false" aria-label="User Profile, Languages and Themes" title="User Profile, Languages & Themes" class="relative w-10 h-10 rounded-full border-2 border-primary/50 bg-primary-container text-on-primary-container hover:border-primary shadow-sm inline-flex items-center justify-center font-label text-label-sm transition-all shrink-0">
        <span id="nn-profile-avatar-glyph" class="material-symbols-outlined text-[22px]" aria-hidden="true">account_circle</span>
        <span id="nn-profile-avatar-initials" class="hidden font-headline text-label-md"></span>
        <span id="nn-profile-online-dot" class="hidden absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-emerald-500 border-2 border-white"></span>
      </button>

      <div id="nn-profile-dropdown" class="hidden bg-surface-card border border-outline p-3.5 flex flex-col gap-3" role="menu">
        <div class="flex items-center justify-between gap-2 pb-2.5 border-b border-outline">
          <div class="min-w-0">
            <p id="nn-dd-user-name" class="font-title text-title-sm text-on-surface truncate" data-nn-no-translate="1">Citizen Account</p>
            <p id="nn-dd-user-sub" class="text-label-sm text-on-surface-variant font-mono truncate">Nanded District Portal</p>
          </div>
          <span id="nn-dd-role-badge" class="px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container font-mono text-[11px] shrink-0">Citizen</span>
        </div>

        <button id="nn-dd-edit-profile" type="button" class="w-full px-3 py-2 rounded-xl bg-primary text-on-primary hover:bg-primary-highlight font-label text-label-md inline-flex items-center justify-between gap-2">
          <span class="inline-flex items-center gap-2">
            <span class="material-symbols-outlined text-[18px]" aria-hidden="true">manage_accounts</span>
            <span>Open / Edit Profile</span>
          </span>
          <span class="material-symbols-outlined text-[16px]" aria-hidden="true">chevron_right</span>
        </button>

        <div class="flex flex-col gap-1.5">
          <span class="text-label-sm font-label text-on-surface-variant">Languages</span>
          <div id="nn-dd-langs" class="grid grid-cols-3 gap-1.5" data-nn-no-translate="1">
            <button type="button" data-nn-dd-lang="mr">मराठी</button>
            <button type="button" data-nn-dd-lang="hi">हिंदी</button>
            <button type="button" data-nn-dd-lang="hg">Hinglish</button>
            <button type="button" data-nn-dd-lang="mg">Minglish</button>
            <button type="button" data-nn-dd-lang="en">English</button>
          </div>
        </div>

        <div class="flex flex-col gap-1.5">
          <span class="text-label-sm font-label text-on-surface-variant">Visual Theme</span>
          <div id="nn-dd-themes" class="grid grid-cols-2 gap-1.5">
            <button type="button" data-nn-dd-theme="river" class="px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface text-label-sm text-left flex items-center gap-1.5 hover:border-primary"><span class="w-2.5 h-2.5 rounded-full bg-teal-600 shrink-0"></span><span class="truncate">River Daylight</span></button>
            <button type="button" data-nn-dd-theme="saffron" class="px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface text-label-sm text-left flex items-center gap-1.5 hover:border-primary"><span class="w-2.5 h-2.5 rounded-full bg-amber-500 shrink-0"></span><span class="truncate">Saffron Sunrise</span></button>
            <button type="button" data-nn-dd-theme="midnight" class="px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface text-label-sm text-left flex items-center gap-1.5 hover:border-primary"><span class="w-2.5 h-2.5 rounded-full bg-indigo-900 shrink-0"></span><span class="truncate">Midnight Indigo</span></button>
            <button type="button" data-nn-dd-theme="emerald-night" class="px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface text-label-sm text-left flex items-center gap-1.5 hover:border-primary"><span class="w-2.5 h-2.5 rounded-full bg-emerald-900 shrink-0"></span><span class="truncate">Emerald Aurora</span></button>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-1.5 pt-1 border-t border-outline">
          <button id="nn-dd-senior" type="button" class="px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface hover:border-primary font-label text-label-sm inline-flex items-center justify-center gap-1">
            <span class="material-symbols-outlined text-[16px] text-primary" aria-hidden="true">accessibility_new</span>
            <span>A+ Senior</span>
          </button>
          <button id="nn-dd-read" type="button" class="px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface hover:border-primary font-label text-label-sm inline-flex items-center justify-center gap-1">
            <span class="material-symbols-outlined text-[16px] text-primary" aria-hidden="true">volume_up</span>
            <span>Read Aloud</span>
          </button>
        </div>

        <div class="flex flex-col gap-1.5">
          <a id="nn-dd-my-grievances" href="/citizen/grievances" class="hidden w-full px-3 py-2 rounded-lg border border-outline bg-surface text-on-surface hover:border-primary font-label text-label-sm inline-flex items-center justify-between">
            <span>My Grievances &amp; Drafts</span>
            <span class="material-symbols-outlined text-[16px]" aria-hidden="true">assignment</span>
          </a>
          <a id="nn-dd-signin" href="/citizen/auth" class="w-full px-3 py-2 rounded-lg bg-primary-container text-on-primary-container hover:bg-primary hover:text-on-primary font-label text-label-sm text-center">Sign In / Register</a>
          <button id="nn-dd-signout" type="button" class="hidden w-full px-3 py-2 rounded-lg border border-urgent/40 bg-urgent-container text-on-urgent-container hover:bg-urgent hover:text-on-urgent font-label text-label-sm">Sign Out</button>
        </div>
      </div>`;

    const menuBtn = document.getElementById("nn-profile-menu-btn");
    const dd = document.getElementById("nn-profile-dropdown");
    let activeCitizen = null;

    const closeDropdown = () => {
      dd?.classList.add("hidden");
      menuBtn?.setAttribute("aria-expanded", "false");
    };
    const toggleDropdown = (e) => {
      e?.stopPropagation();
      const willOpen = dd?.classList.contains("hidden");
      if (willOpen) {
        dd?.classList.remove("hidden");
        menuBtn?.setAttribute("aria-expanded", "true");
        applyLang(getLang());
        applyTheme(localStorage.getItem(STORAGE_THEME) || "river");
      } else {
        closeDropdown();
      }
    };
    menuBtn?.addEventListener("click", toggleDropdown);
    document.addEventListener("click", (e) => {
      if (dd && !dd.classList.contains("hidden") && !shell.contains(e.target)) closeDropdown();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeDropdown();
    });

    qsa("[data-nn-dd-lang]", dd).forEach((b) => {
      b.addEventListener("click", () => {
        const l = normalizeLangCode(b.dataset.nnDdLang || "en");
        applyLang(l);
      });
    });
    qsa("[data-nn-dd-theme]", dd).forEach((b) => {
      b.addEventListener("click", () => {
        applyTheme(b.dataset.nnDdTheme || "river");
      });
    });
    document.getElementById("nn-dd-senior")?.addEventListener("click", () => {
      const next = !document.body.classList.contains("nn-senior-mode");
      document.body.classList.toggle("nn-senior-mode", next);
      localStorage.setItem(STORAGE_SENIOR, next ? "1" : "0");
    });
    document.getElementById("nn-dd-read")?.addEventListener("click", () => {
      closeDropdown();
      document.getElementById("nn-read-aloud")?.click();
    });
    document.getElementById("nn-dd-signout")?.addEventListener("click", async () => {
      try { localStorage.removeItem(STORAGE_ACTIVE_GID); } catch {}
      try { await fetch("/api/v1/citizen/logout", { method: "POST", credentials: "same-origin" }); } catch {}
      location.replace("/");
    });
    document.getElementById("nn-dd-edit-profile")?.addEventListener("click", () => {
      closeDropdown();
      location.href = "/profile";
    });

    const paintCitizenProfile = (cit) => {
      activeCitizen = cit || null;
      const glyph = document.getElementById("nn-profile-avatar-glyph");
      const initEl = document.getElementById("nn-profile-avatar-initials");
      const dot = document.getElementById("nn-profile-online-dot");
      const nm = document.getElementById("nn-dd-user-name");
      const sub = document.getElementById("nn-dd-user-sub");
      const myGrv = document.getElementById("nn-dd-my-grievances");
      const signInLnk = document.getElementById("nn-dd-signin");
      const signOutB = document.getElementById("nn-dd-signout");

      if (cit) {
        const ini = initials(cit.full_name || "Citizen");
        if (initEl && ini) {
          initEl.textContent = ini;
          initEl.classList.remove("hidden");
          glyph?.classList.add("hidden");
        }
        dot?.classList.remove("hidden");
        if (nm) nm.textContent = cit.full_name || "Citizen";
        if (sub) sub.textContent = `${cit.taluka || "Nanded"} • ${cit.phone ? `+91 ******${String(cit.phone).slice(-4)}` : cit.citizen_id || ""}`;
        myGrv?.classList.remove("hidden");
        signInLnk?.classList.add("hidden");
        signOutB?.classList.remove("hidden");
      } else {
        initEl?.classList.add("hidden");
        glyph?.classList.remove("hidden");
        dot?.classList.add("hidden");
        if (nm) nm.textContent = translateTextString("Citizen Account", getLang());
        if (sub) sub.textContent = "Sign in required";
        myGrv?.classList.add("hidden");
        signInLnk?.classList.remove("hidden");
        signOutB?.classList.add("hidden");
        // Strictly block guest browsing on any citizen page (also handles bfcache / expired session)
        const curTarget = sanitizeNextPath(location.pathname + location.search) || "/home";
        location.replace(`/citizen/auth?next=${encodeURIComponent(curTarget)}`);
      }
    };

    // Hydrate current signed-in Citizen profile & sync registered default language/theme if not overridden
    fetch("/api/v1/citizen/me", { credentials: "same-origin", cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        const cit = data?.citizen || (data?.citizen_id ? data : null);
        paintCitizenProfile(cit);
        if (cit) {
          if (cit.is_senior && localStorage.getItem(STORAGE_SENIOR) == null) {
            localStorage.setItem(STORAGE_SENIOR, "1");
            document.body.classList.add("nn-senior-mode");
          }
          if (cit.preferred_language && !localStorage.getItem(STORAGE_LANG)) {
            applyLang(cit.preferred_language);
          }
          if (cit.preferred_theme && !localStorage.getItem(STORAGE_THEME)) {
            applyTheme(cit.preferred_theme);
          }
        }
      })
      .catch(() => paintCitizenProfile(null));

    window.addEventListener("pageshow", (ev) => {
      if (!ev.persisted) return;
      fetch("/api/v1/citizen/me", { credentials: "same-origin", cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => paintCitizenProfile(d?.citizen || (d?.citizen_id ? d : null)))
        .catch(() => paintCitizenProfile(null));
    });

    applyLang(curLang);
    applyTheme(curTheme);
  }

  async function initCitizenProfile() {
    const guestBanner = document.getElementById("profile-guest-banner");
    const heroInit = document.getElementById("profile-hero-initials");
    const heroDot = document.getElementById("profile-verified-dot");
    const heroId = document.getElementById("profile-hero-id");
    const heroTgPill = document.getElementById("profile-hero-tg-pill");
    const heroName = document.getElementById("profile-hero-name");
    const heroSub = document.getElementById("profile-hero-sub");
    const nameIn = document.getElementById("profile-full-name");
    const phoneIn = document.getElementById("profile-phone-readonly");
    const emailIn = document.getElementById("profile-email");
    const talSel = document.getElementById("profile-taluka");
    const wardSel = document.getElementById("profile-ward");
    const seniorIn = document.getElementById("profile-senior");
    const tgAlertsIn = document.getElementById("profile-tg-alerts");
    const tgStatusTxt = document.getElementById("profile-tg-status-text");
    const tgLinkBtn = document.getElementById("profile-tg-link-btn");
    const waAlertsIn = document.getElementById("profile-wa-alerts");
    const waStatusTxt = document.getElementById("profile-wa-status-text");
    const waLinkBtn = document.getElementById("profile-wa-link-btn");
    const curPassIn = document.getElementById("profile-cur-pass");
    const newPassIn = document.getElementById("profile-new-pass");
    const confPassIn = document.getElementById("profile-confirm-pass");
    const passBtn = document.getElementById("profile-pass-btn");
    const saveBtns = [document.getElementById("profile-save-btn"), document.getElementById("profile-top-save-btn")].filter(Boolean);
    const signOutBtn = document.getElementById("profile-signout-btn");
    const deleteWrap = document.getElementById("profile-delete-wrap");
    const deleteBtn = document.getElementById("profile-delete-account-btn");
    const deleteConfirmBox = document.getElementById("profile-delete-confirm-box");
    const deleteCancelBtn = document.getElementById("profile-delete-cancel-btn");
    const deleteConfirmBtn = document.getElementById("profile-delete-confirm-btn");
    const secCard = document.getElementById("profile-security-card");

    let activeCitizen = null;
    let selectedLang = getLang();
    let selectedTheme = localStorage.getItem(STORAGE_THEME) || "river";

    const fillWards = (tal, currentWard = "") => {
      if (!wardSel) return;
      const list = window.NewNivaranMap?.getWardsForTaluka ? window.NewNivaranMap.getWardsForTaluka(tal) : [];
      wardSel.innerHTML = `<option value="">Select Ward / Locality (${esc(tal)})...</option>` +
        list.map((w) => `<option value="${esc(w.name)}">${esc(w.code)} — ${esc(w.name)} (${esc(w.note)})</option>`).join("");
      if (currentWard) {
        const hit = list.find((w) => w.name.toLowerCase() === currentWard.toLowerCase());
        if (hit) wardSel.value = hit.name;
        else {
          const opt = Object.assign(document.createElement("option"), { value: currentWard, textContent: currentWard });
          wardSel.appendChild(opt);
          wardSel.value = currentWard;
        }
      }
    };

    if (talSel) {
      talSel.innerHTML = TALUKAS.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
      talSel.addEventListener("change", () => fillWards(talSel.value || "Nanded", ""));
    }

    const highlightLangPills = (lang) => {
      selectedLang = normalizeLangCode(lang);
      qsa("[data-prof-lang]").forEach((b) => {
        const active = normalizeLangCode(b.dataset.profLang || "") === selectedLang;
        b.className = active
          ? "px-3 py-2.5 rounded-xl bg-primary text-on-primary font-label text-label-sm text-center shadow-sm"
          : "px-3 py-2.5 rounded-xl border border-outline-strong bg-surface text-on-surface font-label text-label-sm text-center hover:border-primary";
      });
    };

    const highlightThemeCards = (th) => {
      selectedTheme = th === "emerald" ? "emerald-night" : (th || "river");
      qsa("[data-prof-theme]").forEach((b) => {
        const active = b.dataset.profTheme === selectedTheme;
        b.classList.toggle("ring-2", active);
        b.classList.toggle("ring-primary", active);
        b.classList.toggle("border-primary", active);
        b.classList.toggle("bg-primary-container", active);
      });
    };

    qsa("[data-prof-lang]").forEach((b) => {
      b.addEventListener("click", () => {
        const l = normalizeLangCode(b.dataset.profLang || "en");
        highlightLangPills(l);
        applyLang(l);
      });
    });

    qsa("[data-prof-theme]").forEach((b) => {
      b.addEventListener("click", () => {
        const th = b.dataset.profTheme || "river";
        highlightThemeCards(th);
        applyTheme(th);
      });
    });

    seniorIn?.addEventListener("change", () => {
      const on = Boolean(seniorIn.checked);
      document.body.classList.toggle("nn-senior-mode", on);
      localStorage.setItem(STORAGE_SENIOR, on ? "1" : "0");
    });

    document.getElementById("profile-test-voice")?.addEventListener("click", () => {
      speakText(translateTextString("Just Speak Your Issue. Watch It Get Solved.", selectedLang), selectedLang);
    });

    const paintPage = (cit) => {
      activeCitizen = cit || null;
      if (cit) {
        guestBanner?.classList.add("hidden");
        secCard?.classList.remove("hidden");
        signOutBtn?.classList.remove("hidden");
        deleteWrap?.classList.remove("hidden");
        const pts = String(cit.full_name || "Citizen").trim().split(/\s+/).filter(Boolean);
        const ini = pts.length >= 2 ? (pts[0][0] + pts[pts.length - 1][0]).toUpperCase() : (pts[0] || "NN").slice(0, 2).toUpperCase();
        if (heroInit) heroInit.textContent = ini;
        heroDot?.classList.remove("hidden");
        if (heroId) heroId.textContent = cit.citizen_id || "Citizen";
        if (heroName) heroName.textContent = cit.full_name || "Citizen";
        const maskedPhone = cit.phone ? `+91 ******${String(cit.phone).slice(-4)}` : "+91 Verified";
        if (heroSub) heroSub.textContent = `${cit.taluka || "Nanded"}${cit.ward ? " • " + cit.ward : ""} • ${maskedPhone}`;
        if (nameIn) { nameIn.disabled = false; nameIn.value = cit.full_name || ""; }
        if (phoneIn) phoneIn.value = maskedPhone;
        if (emailIn) { emailIn.disabled = false; emailIn.value = cit.email || ""; }
        const curTal = cit.taluka || "Nanded";
        if (talSel) talSel.value = TALUKAS.includes(curTal) ? curTal : "Nanded";
        fillWards(curTal, cit.ward || "");
        if (seniorIn) seniorIn.checked = Boolean(cit.is_senior || document.body.classList.contains("nn-senior-mode"));
        if (tgAlertsIn) tgAlertsIn.checked = cit.telegram_alerts !== false;
        if (waAlertsIn) waAlertsIn.checked = cit.whatsapp_alerts !== false;
        if (heroTgPill) {
          heroTgPill.textContent = cit.telegram_linked ? "Telegram Connected ✓" : "Link @Newnivaran_bot";
          heroTgPill.className = cit.telegram_linked
            ? "px-2.5 py-0.5 rounded-full bg-success-container text-on-success-container font-mono text-label-sm"
            : "px-2.5 py-0.5 rounded-full bg-warning-container text-on-warning-container font-mono text-label-sm";
        }
        if (tgStatusTxt) {
          tgStatusTxt.textContent = cit.telegram_linked
            ? "Private alerts & repair photos active for your Telegram."
            : "Tap Open Telegram Bot once and share your phone to activate alerts.";
        }
        if (tgLinkBtn && cit.telegram_bot_url) tgLinkBtn.href = cit.telegram_bot_url;
        if (waStatusTxt) {
          if (!cit.whatsapp_configured) {
            waStatusTxt.textContent = "Ready — configure Twilio env vars on server to enable live WhatsApp delivery.";
          } else if (cit.whatsapp_linked) {
            waStatusTxt.textContent = `Connected (${String(cit.whatsapp_mode || "sandbox").toUpperCase()}) • OTP, alerts & 2-way intake active.`;
          } else {
            waStatusTxt.textContent = cit.whatsapp_mode === "production"
              ? "Ready — approved WhatsApp Business alerts enabled for your mobile."
              : "Sandbox mode — tap Open WhatsApp once and send the join code to activate.";
          }
        }
        if (waLinkBtn) {
          if (cit.whatsapp_join_url && cit.whatsapp_configured) {
            waLinkBtn.href = cit.whatsapp_join_url;
            waLinkBtn.classList.remove("hidden");
          } else {
            waLinkBtn.classList.add("hidden");
          }
        }
        highlightLangPills(cit.preferred_language || selectedLang);
        highlightThemeCards(cit.preferred_theme || selectedTheme);
      } else {
        location.replace("/citizen/auth?next=%2Fprofile");
      }
    };

    const handleSave = async () => {
      const seniorVal = Boolean(seniorIn?.checked);
      localStorage.setItem(STORAGE_SENIOR, seniorVal ? "1" : "0");
      document.body.classList.toggle("nn-senior-mode", seniorVal);
      localStorage.setItem("nn_user_pref_lang", selectedLang);
      applyLang(selectedLang);
      applyTheme(selectedTheme);

      if (!activeCitizen) {
        toast("Local Language & Theme preferences saved!", "success");
        return;
      }
      try {
        saveBtns.forEach((b) => { b.disabled = true; });
        const updated = await api("/api/v1/citizen/me", {
          method: "PATCH",
          body: JSON.stringify({
            full_name: nameIn?.value.trim() || activeCitizen.full_name,
            email: emailIn?.value.trim() || "",
            taluka: talSel?.value || "Nanded",
            ward: wardSel?.value || "",
            preferred_language: selectedLang,
            preferred_theme: selectedTheme,
            telegram_alerts: Boolean(tgAlertsIn?.checked),
            whatsapp_alerts: Boolean(waAlertsIn?.checked),
            is_senior: seniorVal,
          }),
        });
        if (updated?.citizen) {
          paintPage(updated.citizen);
        }
        toast("Profile and preferences updated!", "success");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        saveBtns.forEach((b) => { b.disabled = false; });
      }
    };
    saveBtns.forEach((b) => b.addEventListener("click", handleSave));

    passBtn?.addEventListener("click", async () => {
      const curP = curPassIn?.value || "";
      const newP = newPassIn?.value || "";
      const confP = confPassIn?.value || "";
      if (!curP || newP.length < 6) {
        return toast("Enter current password and a new password (min 6 chars).", "warn");
      }
      if (newP !== confP) {
        return toast("New password and confirmation do not match.", "warn");
      }
      try {
        passBtn.disabled = true;
        await api("/api/v1/citizen/me/password", {
          method: "POST",
          body: JSON.stringify({ current_password: curP, new_password: newP }),
        });
        if (curPassIn) curPassIn.value = "";
        if (newPassIn) newPassIn.value = "";
        if (confPassIn) confPassIn.value = "";
        toast("Password updated securely!", "success");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        passBtn.disabled = false;
      }
    });

    signOutBtn?.addEventListener("click", async () => {
      try { localStorage.removeItem(STORAGE_ACTIVE_GID); } catch {}
      try { await fetch("/api/v1/citizen/logout", { method: "POST", credentials: "same-origin" }); } catch {}
      location.replace("/");
    });

    deleteBtn?.addEventListener("click", () => {
      if (!deleteConfirmBox) return;
      deleteConfirmBox.classList.toggle("hidden");
      if (!deleteConfirmBox.classList.contains("hidden")) {
        deleteConfirmBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });
    deleteCancelBtn?.addEventListener("click", () => {
      deleteConfirmBox?.classList.add("hidden");
    });
    deleteConfirmBtn?.addEventListener("click", async () => {
      try {
        deleteConfirmBtn.disabled = true;
        await api("/api/v1/citizen/me", { method: "DELETE" });
        try {
          localStorage.removeItem(STORAGE_ACTIVE_GID);
          localStorage.removeItem("nn_citizen_lang_synced");
          sessionStorage.removeItem("nn_voice_transcript");
          sessionStorage.removeItem("nn_active_draft_id");
          sessionStorage.removeItem(STORAGE_PENDING_NEXT);
          Object.keys(sessionStorage).forEach((k) => {
            if (k.startsWith("nn_otp_cd_")) sessionStorage.removeItem(k);
          });
        } catch {}
        toast("Account & Telegram link deleted permanently. Your grievances are saved as anonymized Guest history.", "success");
        setTimeout(() => { location.replace("/citizen/auth?mode=register"); }, 350);
      } catch (err) {
        deleteConfirmBtn.disabled = false;
        toast(err.message, "error");
      }
    });

    try {
      const data = await fetch("/api/v1/citizen/me", { credentials: "same-origin", cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null));
      paintPage(data?.citizen || null);
    } catch {
      paintPage(null);
    }
  }

  function boot() {
    window.NewNivaranAssistantRuntime = {
      getLang,
      translateTextString,
      speakText,
      captureVoice,
      api,
      toast
    };
    if (!location.pathname.startsWith("/traces")) {
      initThemeAndA11yDock();
      initCoolButtonAnimations();
    } else {
      initCoolButtonAnimations();
    }
    initGlobalProfileMenu();
    if (location.pathname.startsWith("/traces")) return;
    const handlers = {
      intro: initIntro,
      home: initHome,
      citizen_auth: initCitizenAuth,
      submit: initSubmitChat,
      submit_voice: initVoiceStudio,
      track: initTrackPage,
      track_dispute: initDispute,
      track_rate: initRate,
      citizen_grievances: initCitizenGrievances,
      citizen_profile: initCitizenProfile,
      transparency: initTransparency,
      officer_login: initOfficerLogin,
      officer_queue: initOfficerQueue,
      officer_case_detail: initOfficerCase,
      officer_unmask: initOfficerUnmask,
      officer_work_order: initOfficerWorkOrder,
      officer_radar: initOfficerRadar,
      officer_radar_dispatch: initOfficerRadarDispatch,
      officer_analytics: initOfficerAnalytics,
      officer_policy: initOfficerPolicy,
      officer_settings: initOfficerSettings,
      field_login: initFieldLogin,
      field_dashboard: initFieldDashboard,
      field_orders: initFieldOrders,
      field_order_detail: initFieldOrderDetail,
      field_progress: initFieldProgress,
      field_evidence: initFieldEvidence,
      field_history: initFieldHistory
    };
    const key = resolveHandlerKey();
    if (handlers[key]) handlers[key]();
  }

  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", boot) : boot();
})();
