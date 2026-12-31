(() => {
  "use strict";

  const PHRASES = {
  "History": {
    "mr": "इतिहास",
    "hi": "इतिहास",
    "hg": "History",
    "mg": "Itihaas"
  },
  "Your Saved Conversations": {
    "mr": "तुमचे जतन केलेले संवाद",
    "hi": "आपकी सहेजी गई बातचीत",
    "hg": "Aapki Saved Baatcheet",
    "mg": "Tumchya Save Kelelya Gappa"
  },
  "New Chat": {
    "mr": "नवीन चॅट",
    "hi": "नई चैट",
    "hg": "Nayi Chat",
    "mg": "Navi Chat"
  },
  "Clear History": {
    "mr": "इतिहास साफ करा",
    "hi": "इतिहास साफ करें",
    "hg": "History Clear Karein",
    "mg": "Itihaas Clear Kara"
  },
  "Back to Chat": {
    "mr": "चॅटवर परत जा",
    "hi": "चैट पर वापस जाएं",
    "hg": "Chat Par Wapas",
    "mg": "Chat Var Parat Ja"
  },
  "Open Thread": {
    "mr": "संवाद उघडा",
    "hi": "चैट खोलें",
    "hg": "Chat Kholein",
    "mg": "Chat Ughada"
  },
  "Delete My Account": {
    "mr": "माझे खाते हटवा",
    "hi": "मेरा खाता हटाएं",
    "hg": "Mera Account Delete Karein",
    "mg": "Mazhe Account Delete Kara"
  },
  "Confirm Delete": {
    "mr": "हटवण्याची पुष्टी करा",
    "hi": "हटाने की पुष्टि करें",
    "hg": "Delete Confirm Karein",
    "mg": "Delete Confirm Kara"
  },
  "Resend OTP": {
    "mr": "ओटीपी पुन्हा पाठवा",
    "hi": "ओटीपी फिर से भेजें",
    "hg": "OTP Dobara Bhejein",
    "mg": "OTP Punha Pathva"
  },
  "Wait 1 minute before requesting a new OTP if previous OTP was not received:": {
    "mr": "मागील ओटीपी न मिळाल्यास नवीन ओटीपीसाठी १ मिनिट प्रतीक्षा करा:",
    "hi": "पिछला ओटीपी न मिलने पर नए ओटीपी के लिए १ मिनट प्रतीक्षा करें:",
    "hg": "Pichhla OTP nahi mila toh naye OTP ke liye 1 minute wait karein:",
    "mg": "Adhicha OTP nahi milala tar navin OTP sathi 1 minute thamba:"
  },
  "Sign in to save and view your private chat history.": {
    "mr": "तुमचा खाजगी चॅट इतिहास पाहण्यासाठी आणि जतन करण्यासाठी साइन इन करा.",
    "hi": "अपना निजी चैट इतिहास देखने और सहेजने के लिए साइन इन करें।",
    "hg": "Apni private chat history dekhne aur save karne ke liye sign in karein.",
    "mg": "Tumchi private chat history pahanyasathi ani save karnyasathi sign in kara."
  },
  "Speak Your Grievance. Watch AI & Officers Resolve It.": {
    "mr": "तुमची तक्रार बोला. एआय आणि अधिकारी ती सोडवतील.",
    "hi": "अपनी शिकायत बोलें। एआई और अधिकारी उसे हल करेंगे।",
    "hg": "Apni shikayat bolein. AI aur Officers milkar ise turant solve karenge.",
    "mg": "Tumchi takrar bola. AI ani Officers milun ti turant solve kartil."
  },
  "Voice or text in Marathi, Hindi, Hinglish, Minglish, or English — zero forms, instant tracking, and mandatory human protection for sensitive cases.": {
    "mr": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये आवाज किंवा मजकूर — कोणतेही मोठे फॉर्म नाहीत, त्वरित ट्रॅकिंग आणि संवेदनशील प्रकरणांसाठी पूर्ण गोपनीयता.",
    "hi": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में आवाज़ या संदेश — कोई लंबा फॉर्म नहीं, तुरंत ट्रैकिंग और संवेदनशील मामलों की पूर्ण गोपनीयता।",
    "hg": "Marathi, Hindi, Hinglish, Minglish ya English mein voice ya message bhejein — koi lamba form nahi, live tracking aur sensitive cases par poori privacy.",
    "mg": "Marathi, Hindi, Hinglish, Minglish kinwa English madhe voice kinwa message pathva — kontahi lamba form nahi, live tracking ani sensitive cases var poorna privacy."
  },
  "Speak or type your civic grievance in Marathi, Hindi, Hinglish, Minglish, or English — verified routing, live tracking, and accountable resolution.": {
    "mr": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये तुमची नागरी तक्रार नोंदवा — अचूक विभाग वाटप, थेट ट्रॅकिंग आणि जबाबदार निवारण.",
    "hi": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में अपनी नागरिक शिकायत दर्ज करें — सत्यापित विभाग रूटिंग, लाइव ट्रैकिंग और जवाबदेह समाधान।",
    "hg": "Marathi, Hindi, Hinglish, Minglish ya English mein apni civic complaint register karein — sahi vibhag routing, live tracking aur pakka samadhan.",
    "mg": "Marathi, Hindi, Hinglish, Minglish kinwa English madhe tumchi civic complaint register kara — achuk vibhag routing, live tracking ani pakke samadhan."
  },
  "Hello! Speak or type your grievance in Marathi, Hindi, Hinglish, Minglish, or English.": {
    "mr": "नमस्कार! मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये तुमची तक्रार बोला किंवा लिहा.",
    "hi": "नमस्ते! मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में अपनी शिकायत बोलें या लिखें।",
    "hg": "Namaste! Apni shikayat Marathi, Hindi, Hinglish, Minglish ya English mein bolein ya type karein.",
    "mg": "Namaskar! Tumchi takrar Marathi, Hindi, Hinglish, Minglish kinwa English madhe bola kinwa type kara."
  },
  "Zero-form voice & text intake • Marathi / Hindi / Hinglish / Minglish / English": {
    "mr": "विना-फॉर्म आवाज व मजकूर नोंदणी • मराठी / हिंदी / हिंग्लिश / मिंग्लिश / इंग्रजी",
    "hi": "बिना-फॉर्म आवाज़ व संदेश पंजीकरण • मराठी / हिंदी / हिंग्लिश / मिंग्लिश / अंग्रेजी",
    "hg": "Zero-form voice & text intake • Marathi / Hindi / Hinglish / Minglish / English",
    "mg": "Bina-form voice & text intake • Marathi / Hindi / Hinglish / Minglish / English"
  },
  "Nanded District 2D / 3D Interactive Map": {
    "mr": "नांदेड जिल्हा द्वि-आयामी / त्रि-आयामी नकाशा",
    "hi": "नांदेड़ जिला 2डी / 3डी इंटरैक्टिव मानचित्र",
    "hg": "Nanded Jilha 2D / 3D Live Map",
    "mg": "Nanded Jilha 2D / 3D Live Map"
  },
  "Nanded District Interactive Map (16 Talukas & City)": {
    "mr": "नांदेड जिल्हा नकाशा (१६ तालुके व शहर)",
    "hi": "नांदेड़ जिला मानचित्र (१६ तालुका व शहर)",
    "hg": "Nanded Jilha Map (16 Talukas & City)",
    "mg": "Nanded Jilha Map (16 Talukas & City)"
  },
  "Choose Taluka & Ward on 2D / 3D Nanded Map": {
    "mr": "नांदेड नकाशावर तालुका आणि प्रभाग निवडा",
    "hi": "नांदेड़ मानचित्र पर तालुका और वार्ड चुनें",
    "hg": "Nanded Map par Taluka aur Ward Chunein",
    "mg": "Nanded Map var Taluka ani Ward Nivda"
  },
  "Select Taluka & Ward on 2D / 3D Nanded Map": {
    "mr": "नांदेड नकाशावर तालुका आणि प्रभाग निवडा",
    "hi": "नांदेड़ मानचित्र पर तालुका और वार्ड चुनें",
    "hg": "Nanded Map par Taluka aur Ward Chunein",
    "mg": "Nanded Map var Taluka ani Ward Nivda"
  },
  "Tap Any Taluka to Separate & Choose Its Ward": {
    "mr": "तालुका वेगळा करण्यासाठी व प्रभाग निवडण्यासाठी क्लिक करा",
    "hi": "तालुका अलग करने और वार्ड चुनने के लिए टैप करें",
    "hg": "Kisi bhi Taluka par tap karke Ward chunein",
    "mg": "Konatyahi Talukyavar tap karun Ward nivda"
  },
  "Nanded District GIS • 2D/3D • 16 Talukas & Separate Wards": {
    "mr": "नांदेड जिल्हा जीआयएस • द्विमितीय/त्रिमितीय • १६ तालुके व स्वतंत्र प्रभाग",
    "hi": "नांदेड़ जिला जीआईएस • 2डी/3डी • १६ तालुका व अलग वार्ड",
    "hg": "Nanded Jilha GIS • 2D/3D • 16 Talukas & Alag Wards",
    "mg": "Nanded Jilha GIS • 2D/3D • 16 Talukas & Vegle Wards"
  },
  "2D Flat": {
    "mr": "२डी नकाशा",
    "hi": "2D मानचित्र"
  },
  "3D Relief": {
    "mr": "त्रिमितीय नकाशा",
    "hi": "त्रिमितीय नक्शा",
    "hg": "3D Ubhra",
    "mg": "3D Ubharta"
  },
  "Explode All": {
    "mr": "सर्व तालुके वेगळे करा",
    "hi": "सभी तालुका अलग करें"
  },
  "Join Talukas": {
    "mr": "सर्व तालुके जोडा",
    "hi": "सभी तालुका जोड़ें"
  },
  "Highways & Rail": {
    "mr": "महामार्ग व रेल्वे",
    "hi": "राजमार्ग व रेल",
    "hg": "Highway aur Rail",
    "mg": "Highway ani Rail"
  },
  "Wards & Pins": {
    "mr": "प्रभाग व खुणा",
    "hi": "वार्ड व पिन",
    "hg": "Wards aur Pins",
    "mg": "Wards ani Pins"
  },
  "Live Heatmap": {
    "mr": "थेट उष्णता नकाशा",
    "hi": "लाइव हीटमैप",
    "hg": "Live Heatmap",
    "mg": "Live Heatmap"
  },
  "Boundaries": {
    "mr": "सीमा",
    "hi": "सीमाएं",
    "hg": "Seemayein",
    "mg": "Seema"
  },
  "Rivers": {
    "mr": "नद्या",
    "hi": "नदियाँ",
    "hg": "Nadiyan",
    "mg": "Nadya"
  },
  "Borders": {
    "mr": "शेजारी सीमा",
    "hi": "पड़ोसी सीमाएं",
    "hg": "Baju ki Seema",
    "mg": "Bajuchya Seema"
  },
  "Layers:": {
    "mr": "थर:",
    "hi": "परतें:",
    "hg": "Layers:",
    "mg": "Thar:"
  },
  "1. Talukas List (16 Nanded Talukas)": {
    "mr": "१. तालुका यादी (१६ नांदेड तालुके)",
    "hi": "१. तालुका सूची (१६ नांदेड़ तालुके)",
    "hg": "1. Taluka List (16 Talukas)",
    "mg": "1. Taluka Yadi (16 Talukas)"
  },
  "Taluka (16 Talukas)": {
    "mr": "तालुका (१६ तालुके)",
    "hi": "तालुका (१६ तालुके)",
    "hg": "Taluka (16 Talukas)",
    "mg": "Taluka (16 Talukas)"
  },
  "Ward / Area (Separate List)": {
    "mr": "प्रभाग / परिसर (स्वतंत्र यादी)",
    "hi": "वार्ड / क्षेत्र (अलग सूची)",
    "hg": "Ward / Area (Alag List)",
    "mg": "Ward / Parisar (Vegli Yadi)"
  },
  "Ward / Locality (Separate List)": {
    "mr": "प्रभाग / परिसर (स्वतंत्र यादी)",
    "hi": "वार्ड / इलाका (अलग सूची)",
    "hg": "Ward / Ilaka (Alag List)",
    "mg": "Ward / Parisar (Vegli Yadi)"
  },
  "Selected Location:": {
    "mr": "निवडलेले ठिकाण:",
    "hi": "चयनित स्थान:",
    "hg": "Chuna Hua Ilaka:",
    "mg": "Nivadlele Thikan:"
  },
  "All Nanded Locations": {
    "mr": "सर्व नांदेड ठिकाणे",
    "hi": "सभी नांदेड़ स्थान",
    "hg": "Sabhi Nanded Ilake",
    "mg": "Sarva Nanded Thikane"
  },
  "All Locations": {
    "mr": "सर्व ठिकाणे",
    "hi": "सभी स्थान",
    "hg": "Sabhi Ilake",
    "mg": "Sarva Thikane"
  },
  "Hide 2D/3D Map": {
    "mr": "नकाशा लपवा",
    "hi": "मानचित्र छिपाएं",
    "hg": "Map Chhupayein",
    "mg": "Map Lapva"
  },
  "Show 2D/3D Map": {
    "mr": "नकाशा दाखवा",
    "hi": "मानचित्र दिखाएं",
    "hg": "Map Dikhayein",
    "mg": "Map Dakhva"
  },
  "New Complaint Here": {
    "mr": "येथे नवीन तक्रार नोंदवा",
    "hi": "यहाँ नई शिकायत दर्ज करें",
    "hg": "Yahan Nayi Shikayat Darj Karein",
    "mg": "Ithe Navin Takrar Darj Kara"
  },
  "Godavari River": {
    "mr": "गोदावरी नदी",
    "hi": "गोदावरी नदी",
    "hg": "Godavari Nadi",
    "mg": "Godavari Nadi"
  },
  "Penganga River": {
    "mr": "पैनगंगा नदी",
    "hi": "पैनगंगा नदी",
    "hg": "Penganga Nadi",
    "mg": "Penganga Nadi"
  },
  "Selected Ward:": {
    "mr": "निवडलेला प्रभाग:",
    "hi": "चयनित वार्ड:",
    "hg": "Chuna Hua Ward:",
    "mg": "Nivadlela Ward:"
  },
  "Citizen Confirmation Gate": {
    "mr": "नागरिक पुष्टीकरण द्वार",
    "hi": "नागरिक पुष्टि द्वार",
    "hg": "Citizen Confirmation Gate",
    "mg": "Citizen Confirm Gate"
  },
  "Ticket Draft Summary": {
    "mr": "तक्रार मसुदा सारांश",
    "hi": "शिकायत ड्राफ्ट सारांश",
    "hg": "Ticket Draft Summary",
    "mg": "Ticket Draft Summary"
  },
  "Proposed Category (Editable)": {
    "mr": "सुचवलेली श्रेणी (संपादनीय)",
    "hi": "प्रस्तावित श्रेणी (संपादन योग्य)",
    "hg": "Category (Badal Sakte Hain)",
    "mg": "Category (Badlu Shakta)"
  },
  "Structured Summary (Editable)": {
    "mr": "तक्रार सारांश (संपादनीय)",
    "hi": "संरचित सारांश (संपादन योग्य)",
    "hg": "Summary (Edit Kar Sakte Hain)",
    "mg": "Summary (Edit Karu Shakta)"
  },
  "Structured AI Draft Summary (Editable)": {
    "mr": "एआय मसुदा सारांश (संपादनीय)",
    "hi": "एआई ड्राफ्ट सारांश (संपादन योग्य)",
    "hg": "AI Draft Summary (Editable)",
    "mg": "AI Draft Summary (Editable)"
  },
  "Attached Draft Photos": {
    "mr": "जोडलेले मसुदा फोटो",
    "hi": "संलग्न ड्राफ्ट फोटो",
    "hg": "Draft ke Attached Photos",
    "mg": "Draft la Jodlele Photos"
  },
  "Attach Image": {
    "mr": "फोटो जोडा",
    "hi": "फोटो जोड़ें",
    "hg": "Photo Jodein",
    "mg": "Photo Joda"
  },
  "Attach Photo to Draft": {
    "mr": "मसुद्याला फोटो जोडा",
    "hi": "ड्राफ्ट में फोटो जोड़ें",
    "hg": "Draft mein Photo Jodein",
    "mg": "Draft la Photo Joda"
  },
  "Attached Evidence (Photo / Video)": {
    "mr": "जोडलेले पुरावे (फोटो / व्हिडिओ)",
    "hi": "संलग्न प्रमाण (फोटो / वीडियो)",
    "hg": "Attached Proof (Photo / Video)",
    "mg": "Jodlele Purave (Photo / Video)"
  },
  "Attach File": {
    "mr": "फाइल जोडा",
    "hi": "फ़ाइल जोड़ें",
    "hg": "File Jodein",
    "mg": "File Joda"
  },
  "Geo-Tagged Camera": {
    "mr": "जिओ-टॅग कॅमेरा",
    "hi": "जियो-टैग कैमरा",
    "hg": "Geo-Tagged Camera",
    "mg": "Geo-Tagged Camera"
  },
  "Geo-Tagged Evidence Camera": {
    "mr": "जिओ-टॅग पुरावा कॅमेरा",
    "hi": "जियो-टैग प्रमाण कैमरा",
    "hg": "Geo-Tagged Camera Studio",
    "mg": "Geo-Tagged Camera Studio"
  },
  "Capture Geo-Photo": {
    "mr": "जिओ-फोटो काढा",
    "hi": "जियो-फ़ोटो खींचें",
    "hg": "Geo-Photo Khichein",
    "mg": "Geo-Photo Kadha"
  },
  "Record Geo-Video": {
    "mr": "जिओ-व्हिडिओ रेकॉर्ड करा",
    "hi": "जियो-वीडियो रिकॉर्ड करें"
  },
  "Switch Camera": {
    "mr": "कॅमेरा बदला",
    "hi": "कैमरा बदलें",
    "hg": "Camera Badlein",
    "mg": "Camera Badla"
  },
  "Retake": {
    "mr": "पुन्हा घ्या",
    "hi": "फिर से लें",
    "hg": "Dobara Lein",
    "mg": "Punha Ghya"
  },
  "Use Geo-Photo": {
    "mr": "हा जिओ-फोटो वापरा",
    "hi": "यह जियो-फ़ोटो उपयोग करें",
    "hg": "Ye Geo-Photo Use Karein",
    "mg": "Ha Geo-Photo Vapra"
  },
  "Use Geo-Video": {
    "mr": "हा जिओ-व्हिडिओ वापरा",
    "hi": "यह जियो-वीडियो उपयोग करें",
    "hg": "Ye Geo-Video Use Karein",
    "mg": "Ha Geo-Video Vapra"
  },
  "GPS Locked": {
    "mr": "जीपीएस निश्चित",
    "hi": "जीपीएस लॉक",
    "hg": "GPS Locked",
    "mg": "GPS Lock Zale"
  },
  "Use Device Camera / File Fallback": {
    "mr": "डिव्हाइस कॅमेरा / फाईल निवडा",
    "hi": "डिवाइस कैमरा / फ़ाइल चुनें",
    "hg": "Device Camera / File Chunein",
    "mg": "Device Camera / File Nivda"
  },
  "Photo": {
    "mr": "फोटो",
    "hi": "फोटो",
    "hg": "Photo",
    "mg": "Photo"
  },
  "Track 1: AI Auto-Dispatched": {
    "mr": "मार्ग १: एआय थेट वाटप",
    "hi": "ट्रैक 1: एआई ऑटो-डिस्पैच",
    "hg": "Track 1: AI Auto-Dispatch",
    "mg": "Track 1: AI Auto-Dispatch"
  },
  "Track 2: Sensitive / Human Review": {
    "mr": "मार्ग २: संवेदनशील / अधिकारी तपासणी",
    "hi": "ट्रैक 2: संवेदनशील / मानव समीक्षा",
    "hg": "Track 2: Sensitive Review",
    "mg": "Track 2: Sensitive Review"
  },
  "Track 3: Duplicate / Scam / SLA Verify": {
    "mr": "मार्ग ३: दुहेरी / फसवणूक / एसएलए तपासणी",
    "hi": "ट्रैक 3: डुप्लीकेट / धोखाधड़ी / एसएलए जांच",
    "hg": "Track 3: Dup / Scam / SLA Verify",
    "mg": "Track 3: Dup / Scam / SLA Verify"
  },
  "Approve & Dispatch Crew": {
    "mr": "मंजूर करून पथक पाठवा",
    "hi": "स्वीकृत करें और टीम भेजें",
    "hg": "Approve aur Crew Bhejein",
    "mg": "Approve karun Crew Pathva"
  },
  "Reject Scam": {
    "mr": "फसवणूक नाकारा",
    "hi": "धोखाधड़ी अस्वीकार करें",
    "hg": "Scam Reject Karein",
    "mg": "Scam Nakara"
  },
  "New Grievance": {
    "mr": "नवीन तक्रार",
    "hi": "नई शिकायत",
    "hg": "Nayi Shikayat",
    "mg": "Navin Takrar"
  },
  "Open New Grievance": {
    "mr": "नवीन तक्रार उघडा",
    "hi": "नई शिकायत खोलें",
    "hg": "Nayi Shikayat Kholein",
    "mg": "Navin Takrar Ughada"
  },
  "Track & Confirm": {
    "mr": "ट्रॅक व खात्री करा",
    "hi": "ट्रैक व पुष्टि करें",
    "hg": "Track aur Confirm Karein",
    "mg": "Track ani Confirm Kara"
  },
  "Enter Citizen Portal": {
    "mr": "नागरिक पोर्टलमध्ये प्रवेश करा",
    "hi": "नागरिक पोर्टल खोलें",
    "hg": "Citizen Portal Kholein",
    "mg": "Citizen Portal Ughada"
  },
  "Enter Portal": {
    "mr": "पोर्टल उघडा",
    "hi": "पोर्टल खोलें",
    "hg": "Portal Kholein",
    "mg": "Portal Ughada"
  },
  "Citizen Register": {
    "mr": "नागरिक नोंदणी",
    "hi": "नागरिक पंजीकरण",
    "hg": "Citizen Register",
    "mg": "Citizen Nondni"
  },
  "Back to Intro": {
    "mr": "मुख्य परिचय पृष्ठावर परत जा",
    "hi": "परिचय पृष्ठ पर वापस जाएं",
    "hg": "Intro par Wapas Jayein",
    "mg": "Intro var Parat Ja"
  },
  "Add Grievance": {
    "mr": "तक्रार नोंदवा",
    "hi": "शिकायत दर्ज करें",
    "hg": "Complaint Add Karein",
    "mg": "Takrar Add Kara"
  },
  "Track Grievance": {
    "mr": "तक्रार ट्रॅक करा",
    "hi": "शिकायत ट्रैक करें",
    "hg": "Complaint Track Karein",
    "mg": "Takrar Track Kara"
  },
  "File Complaint Now": {
    "mr": "आत्ताच तक्रार नोंदवा",
    "hi": "अभी शिकायत दर्ज करें",
    "hg": "Abhi Complaint Darj Karein",
    "mg": "Atach Takrar Darj Kara"
  },
  "Track Live Status": {
    "mr": "थेट स्थिती तपासा",
    "hi": "लाइव स्थिति देखें",
    "hg": "Live Status Dekhein",
    "mg": "Live Status Paha"
  },
  "Public Trace Logs": {
    "mr": "सार्वजनिक पडताळणी नोंदी",
    "hi": "सार्वजनिक ट्रेस लॉग",
    "hg": "Public Trace Logs",
    "mg": "Sarvajanik Trace Nondi"
  },
  "Copy Judge Link": {
    "mr": "जज लिंक कॉपी करा",
    "hi": "जज लिंक कॉपी करें",
    "hg": "Judge Link Copy Karein",
    "mg": "Judge Link Copy Kara"
  },
  "All Live Cases": {
    "mr": "सर्व थेट प्रकरणे",
    "hi": "सभी लाइव मामले",
    "hg": "Sabhi Live Cases",
    "mg": "Sarva Live Cases"
  },
  "Video": {
    "mr": "व्हिडिओ",
    "hi": "वीडियो",
    "hg": "Video",
    "mg": "Video"
  },
  "Draft (Not Submitted)": {
    "mr": "मसुदा (सबमिट नाही)",
    "hi": "ड्राफ्ट (सबमिट नहीं)",
    "hg": "Draft (Submit Nahi Hua)",
    "mg": "Draft (Submit Nahi)"
  },
  "Resume Draft": {
    "mr": "मसुदा पुन्हा उघडा",
    "hi": "ड्राफ्ट फिर से खोलें",
    "hg": "Draft Aage Badhayein",
    "mg": "Draft Punha Ughada"
  },
  "Only Problems Added": {
    "mr": "केवळ तक्रारीची माहिती ग्राह्य",
    "hi": "केवल समस्या विवरण स्वीकृत"
  },
  "Share Your Problem Only": {
    "mr": "फक्त तुमची समस्या लिहा",
    "hi": "कृपया केवल अपनी समस्या बताएँ"
  },
  "NewNivaran Sahayak": {
    "mr": "न्यूनिवारण सहाय्यक",
    "hi": "न्यूनिवारण सहायक",
    "hg": "NewNivaran Sahayak",
    "mg": "NewNivaran Sahayak"
  },
  "Intake Assistant": {
    "mr": "नोंदणी सहाय्यक",
    "hi": "पंजीकरण सहायक",
    "hg": "Intake Sahayak",
    "mg": "Nondani Sahayak"
  },
  "Full Voice Studio": {
    "mr": "पूर्ण आवाज स्टुडिओ",
    "hi": "पूर्ण आवाज़ स्टूडियो",
    "hg": "Poora Voice Studio",
    "mg": "Poorna Voice Studio"
  },
  "Back to Chat Intake": {
    "mr": "चॅट नोंदणीवर परत जा",
    "hi": "चैट पंजीकरण पर वापस जाएं",
    "hg": "Chat Intake par Wapas Jayein",
    "mg": "Chat Intake var Parat Ja"
  },
  "Live Transcript (Editable)": {
    "mr": "थेट लिप्यंतर (संपादनीय)",
    "hi": "लाइव ट्रांसक्रिप्ट (संपादन योग्य)",
    "hg": "Live Transcript (Editable)",
    "mg": "Live Transcript (Editable)"
  },
  "Live AI Ticket Draft": {
    "mr": "थेट एआय तक्रार मसुदा",
    "hi": "लाइव एआई शिकायत ड्राफ्ट",
    "hg": "Live AI Ticket Draft",
    "mg": "Live AI Ticket Draft"
  },
  "Awaiting Grievance Input": {
    "mr": "तक्रारीच्या प्रतीक्षेत",
    "hi": "शिकायत की प्रतीक्षा",
    "hg": "Shikayat ka Intezaar",
    "mg": "Takrarichi Vaat Pahat Aahe"
  },
  "Ready to Submit": {
    "mr": "सबमिट करण्यास तयार",
    "hi": "सबमिट करने के लिए तैयार",
    "hg": "Submit Karne ko Taiyar",
    "mg": "Submit Karayala Tayar"
  },
  "My Grievances & Saved Drafts": {
    "mr": "माझ्या तक्रारी आणि जतन केलेले मसुदे",
    "hi": "मेरी शिकायतें और सहेजे गए ड्राफ्ट",
    "hg": "Meri Shikayatein aur Saved Drafts",
    "mg": "Mazhya Takrari ani Saved Drafts"
  },
  "Track all submitted tickets, edit saved drafts, or reopen resolved cases.": {
    "mr": "सर्व नोंदवलेल्या तक्रारी पहा, मसुदे संपादित करा किंवा बंद प्रकरणे पुन्हा उघडा.",
    "hi": "सभी दर्ज शिकायतें ट्रैक करें, ड्राफ्ट संपादित करें या मामले पुनः खोलें।",
    "hg": "Sabhi submitted tickets track karein, drafts edit karein ya case reopen karein.",
    "mg": "Sarva submitted tickets track kara, drafts edit kara kinwa case punha ughada."
  },
  "Start Voice / Text Complaint": {
    "mr": "आवाज / मजकूर तक्रार नोंदवा",
    "hi": "आवाज़ / टेक्स्ट शिकायत दर्ज करें",
    "hg": "Voice / Text Complaint Darj Karein",
    "mg": "Voice / Text Takrar Darj Kara"
  },
  "Active Departments": {
    "mr": "सक्रिय विभाग",
    "hi": "सक्रिय विभाग",
    "hg": "Chalu Vibhag",
    "mg": "Chalu Vibhag"
  },
  "Resolved Cases": {
    "mr": "सोडवलेली प्रकरणे",
    "hi": "निस्तारित मामले",
    "hg": "Solve Hue Cases",
    "mg": "Solve Zalele Cases"
  },
  "Active Open Cases": {
    "mr": "सुरू असलेली प्रकरणे",
    "hi": "सक्रिय मामले",
    "hg": "Chalu Open Cases",
    "mg": "Chalu Open Cases"
  },
  "Protected Cases": {
    "mr": "संरक्षित प्रकरणे",
    "hi": "सुरक्षित मामले",
    "hg": "Protected Cases",
    "mg": "Protected Cases"
  },
  "No Water Supply": {
    "mr": "पाणीपुरवठा बंद",
    "hi": "पानी की आपूर्ति नहीं",
    "hg": "Paani Nahi Aa Raha",
    "mg": "Pani Yet Nahi Aahe"
  },
  "Damaged Road": {
    "mr": "खराब रस्ता / खड्डे",
    "hi": "टूटी सड़क / गड्ढे",
    "hg": "Road Kharab / Khadde",
    "mg": "Rasta Kharab / Khadde"
  },
  "Exposed Wire": {
    "mr": "उघडी विजेची तार",
    "hi": "खुला बिजली का तार",
    "hg": "Khula Bijli ka Taar",
    "mg": "Ughti Vijechi Wire"
  },
  "Confidential Report": {
    "mr": "गोपनीय तक्रार",
    "hi": "गोपनीय शिकायत",
    "hg": "Confidential Report",
    "mg": "Gopaniya Takrar"
  },
  "Speak Naturally": {
    "mr": "सहजपणे बोला",
    "hi": "स्वाभाविक रूप से बोलें",
    "hg": "Apni Bhasha mein Bolein",
    "mg": "Tumchya Bhashet Bola"
  },
  "Humans Guard Sensitive Cases": {
    "mr": "संवेदनशील प्रकरणांवर अधिकारी सुरक्षा",
    "hi": "संवेदनशील मामलों की अधिकारी द्वारा सुरक्षा"
  },
  "Real-Time Transparency": {
    "mr": "थेट पारदर्शकता",
    "hi": "रियल-टाइम पारदर्शिता",
    "hg": "Live Transparency",
    "mg": "Live Transparency"
  },
  "Common reports:": {
    "mr": "नेहमीच्या तक्रारी:",
    "hi": "आम शिकायतें:",
    "hg": "Aam Shikayatein:",
    "mg": "Nemichya Takrari:"
  },
  "My Grievances": {
    "mr": "माझ्या तक्रारी",
    "hi": "मेरी शिकायतें",
    "hg": "Meri Shikayatein",
    "mg": "Mazhya Takrari"
  },
  "District Transparency": {
    "mr": "जिल्हा पारदर्शकता",
    "hi": "जिला पारदर्शिता",
    "hg": "Jilha Transparency",
    "mg": "Jilha Transparency"
  },
  "Transparency": {
    "mr": "पारदर्शकता",
    "hi": "पारदर्शिता",
    "hg": "Transparency",
    "mg": "Transparency"
  },
  "Track Ticket": {
    "mr": "तक्रार ट्रॅक करा",
    "hi": "शिकायत ट्रैक करें",
    "hg": "Ticket Track Karein",
    "mg": "Ticket Track Kara"
  },
  "Track Status": {
    "mr": "स्थिती तपासा",
    "hi": "स्थिति देखें",
    "hg": "Status Dekhein",
    "mg": "Status Paha"
  },
  "Track Live": {
    "mr": "थेट ट्रॅक करा",
    "hi": "लाइव ट्रैक करें",
    "hg": "Live Track Karein",
    "mg": "Live Track Kara"
  },
  "Sign In / Register": {
    "mr": "लॉगिन / नोंदणी",
    "hi": "साइन-इन / पंजीकरण",
    "hg": "Sign In / Register",
    "mg": "Login / Nondni"
  },
  "Officer Portal": {
    "mr": "अधिकारी पोर्टल",
    "hi": "अधिकारी पोर्टल",
    "hg": "Officer Portal",
    "mg": "Adhikari Portal"
  },
  "Field Crew Portal": {
    "mr": "फील्ड पथक पोर्टल",
    "hi": "फ़ील्ड दल पोर्टल",
    "hg": "Field Crew Portal",
    "mg": "Field Crew Portal"
  },
  "Field Worker Login": {
    "mr": "फील्ड वर्कर लॉगिन",
    "hi": "फ़ील्ड वर्कर लॉगिन",
    "hg": "Field Worker Sign-In",
    "mg": "Field Worker Login"
  },
  "Field Worker Dashboard": {
    "mr": "फील्ड वर्कर डॅशबोर्ड",
    "hi": "फ़ील्ड वर्कर डैशबोर्ड",
    "hg": "Field Worker Dashboard",
    "mg": "Field Worker Dashboard"
  },
  "Officer Command Portal Sign-In": {
    "mr": "अधिकारी कमांड पोर्टल लॉगिन",
    "hi": "अधिकारी कमांड पोर्टल साइन-इन",
    "hg": "Officer Command Portal Sign-In",
    "mg": "Officer Command Portal Sign-In"
  },
  "Confirm & Submit Ticket": {
    "mr": "तपशील तपासून तक्रार नोंदवा",
    "hi": "पुष्टि करें और शिकायत दर्ज करें",
    "hg": "Confirm aur Ticket Submit Karein",
    "mg": "Confirm karun Ticket Submit Kara"
  },
  "Analyze & Submit Voice Complaint": {
    "mr": "तपासून आवाज तक्रार नोंदवा",
    "hi": "जाँचें और आवाज़ शिकायत दर्ज करें",
    "hg": "AI Check aur Voice Complaint Submit Karein",
    "mg": "AI Check karun Voice Takrar Submit Kara"
  },
  "Use Transcript in Draft": {
    "mr": "मजकूर मसुद्यात वापरा",
    "hi": "टेक्स्ट ड्राफ्ट में भेजें",
    "hg": "Ye Text Draft mein Use Karein",
    "mg": "Ha Text Draft Madhe Use Kara"
  },
  "Start Recording": {
    "mr": "रेकॉर्डिंग सुरू करा",
    "hi": "रिकॉर्डिंग शुरू करें",
    "hg": "Recording Shuru Karein",
    "mg": "Recording Suru Kara"
  },
  "Stop Recording": {
    "mr": "रेकॉर्डिंग थांबवा",
    "hi": "रिकॉर्डिंग रोकें"
  },
  "Speak More / Record": {
    "mr": "अजून बोला / रेकॉर्ड करा",
    "hi": "और बोलें / रिकॉर्ड करें",
    "hg": "Aur Bolein / Record Karein",
    "mg": "Ajun Bola / Record Kara"
  },
  "Read Aloud": {
    "mr": "पृष्ठ ऐका",
    "hi": "पृष्ठ सुनें",
    "hg": "Padhkar Sunayein",
    "mg": "Vachun Dakhva"
  },
  "Stop Reading": {
    "mr": "वाचन थांबवा",
    "hi": "पढ़ना रोकें",
    "hg": "Padhna Rokein",
    "mg": "Vachan Thambva"
  },
  "A+ Senior": {
    "mr": "मोठे अक्षर A+",
    "hi": "बड़े अक्षर A+",
    "hg": "A+ Bada Text",
    "mg": "A+ Mothe Akshar"
  },
  "Light · River Daylight": {
    "mr": "प्रकाश · नदी दिवस",
    "hi": "लाइट · रिवर डेलाइट",
    "hg": "Light · River Daylight",
    "mg": "Light · River Daylight"
  },
  "Light · Saffron Sunrise": {
    "mr": "प्रकाश · भगवी सकाळ",
    "hi": "लाइट · केसरिया सुबह",
    "hg": "Light · Saffron Sunrise",
    "mg": "Light · Saffron Sunrise"
  },
  "Dark · Midnight Indigo": {
    "mr": "गडद · मध्यरात्र निळी",
    "hi": "डार्क · मिडनाइट इंडिगो",
    "hg": "Dark · Midnight Indigo",
    "mg": "Dark · Midnight Indigo"
  },
  "Dark · Emerald Aurora": {
    "mr": "गडद · पाचू रात्र",
    "hi": "डार्क · एमराल्ड रात्रि",
    "hg": "Dark · Emerald Aurora",
    "mg": "Dark · Emerald Aurora"
  },
  "Back to Home": {
    "mr": "मुख्य पृष्ठावर परत जा",
    "hi": "मुख्य पृष्ठ पर वापस जाएं",
    "hg": "Home par Wapas Jayein",
    "mg": "Home var Parat Ja"
  },
  "Sign Out": {
    "mr": "बाहेर पडा",
    "hi": "साइन आउट करें",
    "hg": "Sign Out",
    "mg": "Sign Out Kara"
  },
  "File Complaint": {
    "mr": "तक्रार नोंदवा",
    "hi": "शिकायत दर्ज करें",
    "hg": "Shikayat Darj Karein",
    "mg": "Takrar Darj Kara"
  },
  "New Complaint": {
    "mr": "नवीन तक्रार",
    "hi": "नई शिकायत",
    "hg": "Nayi Shikayat",
    "mg": "Navin Takrar"
  },
  "No Live Cases Yet": {
    "mr": "अद्याप थेट तक्रार नाही",
    "hi": "अभी कोई लाइव शिकायत नहीं",
    "hg": "Abhi Koi Live Case Nahi",
    "mg": "Ajun Kontahi Live Case Nahi"
  },
  "In Progress": {
    "mr": "काम सुरू आहे",
    "hi": "प्रगति पर",
    "hg": "Kaam Chalu Hai",
    "mg": "Kaam Chalu Aahe"
  },
  "Policy Held": {
    "mr": "धोरण तपासणीत",
    "hi": "नीति जांच में",
    "hg": "Policy Review Hold",
    "mg": "Policy Review Hold"
  },
  "Auto-detect from your message...": {
    "mr": "तुमच्या संदेशावरून आपोआप ओळखली जाईल...",
    "hi": "आपके संदेश से स्वतः पहचानी जाएगी..."
  },
  "Select Ward / Locality...": {
    "mr": "प्रभाग / परिसर निवडा...",
    "hi": "वार्ड / क्षेत्र चुनें...",
    "hg": "Ward / Area Chunein...",
    "mg": "Ward / Parisar Nivda..."
  },
  "Select Ward...": {
    "mr": "प्रभाग निवडा...",
    "hi": "वार्ड चुनें...",
    "hg": "Ward Chunein...",
    "mg": "Ward Nivda..."
  },
  "Enter Ticket ID": {
    "mr": "तक्रार क्रमांक टाका",
    "hi": "शिकायत नंबर डालें",
    "hg": "Ticket ID Daalein",
    "mg": "Ticket ID Taka"
  },
  "Search 16 talukas or any ward (e.g. Vazirabad, Kinwat)...": {
    "mr": "१६ तालुके किंवा प्रभाग शोधा (उदा. वजिराबाद, किनवट)...",
    "hi": "१६ तालुका या कोई वार्ड खोजें (जैसे वजीराबाद, किनवट)...",
    "hg": "16 talukas ya koi ward khojein (Vazirabad, Kinwat)...",
    "mg": "16 talukas kinwa ward shodha (Vazirabad, Kinwat)..."
  },
  "NewNivaran — Live Agentic Trace & SHA-256 Audit Explorer": {
    "mr": "न्यूनिवारण — थेट एजंटिक ट्रेस व एसएचए-२५६ ऑडिट खाते",
    "hi": "न्यूनिवारण — लाइव एजेंटिक ट्रेस व ऑडिट खाता",
    "hg": "NewNivaran — Live Agentic Trace & Audit Explorer",
    "mg": "NewNivaran — Live Agentic Trace & Audit Explorer"
  },
  "Expected 6-Agent LangGraph Pipeline": {
    "mr": "अपेक्षित ६-एजंट प्रणाली प्रवाह",
    "hi": "अपेक्षित ६-एजेंट कार्यप्रवाह",
    "hg": "6-Agent LangGraph Pipeline",
    "mg": "6-Agent LangGraph Pipeline"
  },
  "SHA-256 Chain Integrity": {
    "mr": "ऑडिट साखळी अखंडता",
    "hi": "ऑडिट श्रृंखला अखंडता",
    "hg": "SHA-256 Chain Integrity",
    "mg": "SHA-256 Chain Integrity"
  },
  "Public Trace Spans Loaded": {
    "mr": "एकूण सार्वजनिक ट्रेस नोंदी",
    "hi": "कुल सार्वजनिक ट्रेस",
    "hg": "Public Trace Spans",
    "mg": "Public Trace Spans"
  },
  "AI_SYSTEM Decisions": {
    "mr": "एआय प्रणाली निर्णय",
    "hi": "एआई सिस्टम निर्णय",
    "hg": "AI_SYSTEM Faisle",
    "mg": "AI_SYSTEM Nirnay"
  },
  "Consolidated Incident Groups": {
    "mr": "एकत्रित घटना समूह",
    "hi": "एकीकृत घटना समूह",
    "hg": "Ekathit Incident Groups",
    "mg": "Ekatra Incident Groups"
  },
  "VERIFIED ✓": {
    "mr": "पडताळणी पूर्ण ✓",
    "hi": "सत्यापित ✓",
    "hg": "Verified ✓",
    "mg": "Verified ✓"
  },
  "Show password": {
    "mr": "पासवर्ड दाखवा",
    "hi": "पासवर्ड दिखाएं",
    "hg": "Password Dikhayein",
    "mg": "Password Dakhva"
  },
  "Hide password": {
    "mr": "पासवर्ड लपवा",
    "hi": "पासवर्ड छिपाएं",
    "hg": "Password Chhupayein",
    "mg": "Password Lapva"
  },
  "Public Works Department": {
    "mr": "सार्वजनिक बांधकाम विभाग",
    "hi": "लोक निर्माण विभाग"
  },
  "Water Supply Department": {
    "mr": "पाणीपुरवठा विभाग",
    "hi": "जल आपूर्ति विभाग"
  },
  "Sanitation Department": {
    "mr": "स्वच्छता विभाग",
    "hi": "स्वच्छता विभाग"
  },
  "Public Health Department": {
    "mr": "सार्वजनिक आरोग्य विभाग",
    "hi": "लोक स्वास्थ्य विभाग"
  },
  "Electricity Distribution Department": {
    "mr": "वीज वितरण विभाग",
    "hi": "विद्युत वितरण विभाग"
  },
  "Revenue Department": {
    "mr": "महसूल विभाग",
    "hi": "राजस्व विभाग"
  },
  "Rural Development Department": {
    "mr": "ग्रामविकास विभाग",
    "hi": "ग्रामीण विकास विभाग"
  },
  "Municipal Administration": {
    "mr": "नगरपालिका प्रशासन",
    "hi": "नगर प्रशासन"
  },
  "Women and Child Development Department": {
    "mr": "महिला व बालविकास विभाग",
    "hi": "महिला एवं बाल विकास विभाग"
  },
  "Social Justice Department": {
    "mr": "सामाजिक न्याय विभाग",
    "hi": "सामाजिक न्याय विभाग"
  },
  "Education Department": {
    "mr": "शिक्षण विभाग",
    "hi": "शिक्षा विभाग"
  },
  "Transport Department": {
    "mr": "परिवहन विभाग",
    "hi": "परिवहन विभाग"
  },
  "Agriculture Department": {
    "mr": "कृषी विभाग",
    "hi": "कृषि विभाग"
  },
  "Animal Husbandry Department": {
    "mr": "पशुसंवर्धन विभाग",
    "hi": "पशुपालन विभाग"
  },
  "Food and Civil Supplies Department": {
    "mr": "अन्न व नागरी पुरवठा विभाग",
    "hi": "खाद्य एवं नागरिक आपूर्ति विभाग"
  },
  "Police / Public Safety Liaison": {
    "mr": "पोलीस / सार्वजनिक सुरक्षा संपर्क कक्ष",
    "hi": "पुलिस / जन सुरक्षा संपर्क प्रकोष्ठ"
  },
  "District Women Support Cell": {
    "mr": "जिल्हा महिला सहाय्य कक्ष",
    "hi": "जिला महिला सहायता प्रकोष्ठ"
  },
  "District Child Protection Unit": {
    "mr": "जिल्हा बाल संरक्षण कक्ष",
    "hi": "जिला बाल संरक्षण इकाई"
  },
  "Disaster Management Cell": {
    "mr": "आपत्ती व्यवस्थापन कक्ष",
    "hi": "आपदा प्रबंधन प्रकोष्ठ"
  },
  "Tamper-evident AI_SYSTEM traces and SHA-256 audit chains.": {
    "mr": "छेडछाड-अभेद्य एआय प्रणाली ट्रेस व एसएचए-२५६ ऑडिट साखळ्या.",
    "hi": "छेड़छाड़-रोधी एआई सिस्टम ट्रेस और एसएचए-256 ऑडिट श्रृंखलाएं।",
    "hg": "Tamper-evident AI_SYSTEM traces aur SHA-256 audit chains.",
    "mg": "Tamper-evident AI_SYSTEM traces ani SHA-256 audit chains."
  },
  "District Grievance Coordination Cell": {
    "mr": "जिल्हा तक्रार समन्वय कक्ष",
    "hi": "जिला शिकायत समन्वय प्रकोष्ठ"
  },
  "We are here to solve your grievances": {
    "mr": "तुमच्या तक्रारी सोडवण्यासाठी आम्ही येथे आहोत",
    "hi": "हम आपकी शिकायतें हल करने के लिए यहाँ हैं",
    "hg": "Hum aapki shikayatein solve karne ke liye yahan hain",
    "mg": "Tumchya takrari solve karnyasathi aamhi ithe aahot"
  },
  "AI-Assisted Public Grievance Redressal · Meet NIVA": {
    "mr": "एआय-सहाय्यित सार्वजनिक तक्रार निवारण · निवाला भेटा",
    "hi": "एआई-सहायता प्राप्त जन शिकायत निवारण · निवा से मिलें",
    "hg": "AI-Assisted Public Grievance Redressal · NIVA se Milein",
    "mg": "AI-Assisted Public Grievance Redressal · NIVA la Bheta"
  },
  "Click NIVA's portrait or the icon on the right anytime to talk or ask questions in Marathi, Hindi, Hinglish, Minglish, or English.": {
    "mr": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये बोलण्यासाठी किंवा प्रश्न विचारण्यासाठी निवाच्या प्रतिमेवर किंवा उजव्या बाजूच्या आयकॉनवर कधीही क्लिक करा.",
    "hi": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेजी में बात करने या प्रश्न पूछने के लिए कभी भी निवा की तस्वीर या दाईं ओर दिए गए आइकन पर क्लिक करें।",
    "hg": "Marathi, Hindi, Hinglish, Minglish ya English mein baat karne ke liye kabhi bhi NIVA ke portrait ya right side icon par click karein.",
    "mg": "Marathi, Hindi, Hinglish, Minglish kinwa English madhe bolnyasathi NIVA chya portrait var kinwa ujvyakadil icon var kadhihi click kara."
  },
  "Choose a Department to File Grievance": {
    "mr": "तक्रार नोंदवण्यासाठी विभाग निवडा",
    "hi": "शिकायत दर्ज करने के लिए विभाग चुनें",
    "hg": "Shikayat darj karne ke liye department chunein",
    "mg": "Takrar nondvayala department nivda"
  },
  "Click any department below — it opens the grievance box with that department selected so you just share your problem and area.": {
    "mr": "खालीलपैकी कोणत्याही विभागावर क्लिक करा — त्या विभागासह तक्रार बॉक्स उघडेल, तुम्हाला फक्त तुमची समस्या आणि परिसर सांगायचा आहे.",
    "hi": "नीचे किसी भी विभाग पर क्लिक करें — उस विभाग के साथ शिकायत बॉक्स खुल जाएगा, आपको बस अपनी समस्या और क्षेत्र बताना होगा।",
    "hg": "Neeche kisi bhi department par click karein — wo select hokar complaint box khulega, bas apni problem aur area batayein.",
    "mg": "Khalil konatyahi department var click kara — to department select houn takrar box ughdel, fakt problem ani area sanga."
  },
  "Click any department below — it opens the grievance box with that department pre-selected so you just speak or type your problem and area.": {
    "mr": "खालीलपैकी कोणत्याही विभागावर क्लिक करा — त्या विभागासह तक्रार बॉक्स उघडेल, तुम्हाला फक्त तुमची समस्या आणि परिसर सांगायचा आहे.",
    "hi": "नीचे किसी भी विभाग पर क्लिक करें — उस विभाग के साथ शिकायत बॉक्स खुल जाएगा, आपको बस अपनी समस्या और क्षेत्र बताना होगा।",
    "hg": "Neeche kisi bhi department par click karein — wo select hokar complaint box khulega, bas apni problem aur area batayein.",
    "mg": "Khalil konatyahi department var click kara — to department select houn takrar box ughdel, fakt problem ani area sanga."
  },
  "Nanded District Civic Grievance Redressal Platform": {
    "mr": "नांदेड जिल्हा नागरी तक्रार निवारण व्यासपीठ",
    "hi": "नांदेड़ जिला नागरिक शिकायत निवारण मंच",
    "hg": "Nanded Jilha Nagrik Shikayat Nivaran Manch",
    "mg": "Nanded Jilha Nagrik Takrar Nivaran Manch"
  },
  "Public District Transparency & SLA Charters": {
    "mr": "सार्वजनिक जिल्हा पारदर्शकता व सेवा हमी सनद",
    "hi": "सार्वजनिक जिला पारदर्शिता एवं सेवा समय-सीमा चार्टर",
    "hg": "Public District Transparency aur SLA Charters",
    "mg": "Sarvajanik Jilha Transparency ani SLA Charters"
  },
  "Live resolution metrics across all 20 Nanded District departments (D001–D020).": {
    "mr": "नांदेड जिल्ह्यातील सर्व २० विभागांमधील (D001–D020) थेट निवारण आकडेवारी.",
    "hi": "नांदेड़ जिले के सभी २० विभागों (D001–D020) के लाइव निस्तारण आँकड़े।",
    "hg": "Nanded Jilha ke sabhi 20 vibhagon (D001–D020) ke live metrics.",
    "mg": "Nanded Jilhyatil sarva 20 vibhaganchi (D001–D020) live mahiti."
  },
  "Nanded District Reference Dataset (800 Historical Records • 30 Categories • 20 Departments)": {
    "mr": "नांदेड जिल्हा संदर्भ माहिती संच (८०० ऐतिहासिक नोंदी • ३० श्रेण्या • २० विभाग)",
    "hi": "नांदेड़ जिला संदर्भ डेटा संग्रह (८०० ऐतिहासिक रिकॉर्ड • ३० श्रेणियां • २० विभाग)",
    "hg": "Nanded District Reference Dataset (800 Historical Records • 30 Categories • 20 Departments)",
    "mg": "Nanded District Reference Dataset (800 Historical Records • 30 Categories • 20 Departments)"
  },
  "Dataset Overview, Policy Gate Matrix & Trained CUDA ML Models": {
    "mr": "माहिती संच आढावा, धोरण नियम तक्ता आणि प्रशिक्षित एआय मॉडेल्स",
    "hi": "डेटा संग्रह विवरण, नीति नियम तालिका और प्रशिक्षित एआई मॉडल",
    "hg": "Dataset Overview, Policy Gate Matrix aur Trained CUDA ML Models",
    "mg": "Dataset Overview, Policy Gate Matrix ani Trained CUDA ML Models"
  },
  "Category Policy Source of Truth (C001–C030)": {
    "mr": "श्रेणी धोरण मूळ नियम (C001–C030)",
    "hi": "श्रेणी नीति मुख्य नियम (C001–C030)",
    "hg": "Category Policy Source of Truth (C001–C030)",
    "mg": "Category Policy Source of Truth (C001–C030)"
  },
  "800-Record Grievance History Explorer": {
    "mr": "८००-नोंदींचा तक्रार इतिहास अन्वेषक",
    "hi": "८००-रिकॉर्ड शिकायत इतिहास खोजक",
    "hg": "800-Record Grievance History Explorer",
    "mg": "800-Record Grievance History Explorer"
  },
  "Assessment & Attached Evidence": {
    "mr": "मूल्यमापन आणि जोडलेले पुरावे",
    "hi": "मूल्यांकन और संलग्न प्रमाण",
    "hg": "Assessment aur Attached Proof",
    "mg": "Mulyamapan ani Jodlele Purave"
  },
  "Citizen Updates & Alert Log": {
    "mr": "नागरिक अद्यतने व सूचना नोंद",
    "hi": "नागरिक अपडेट और चेतावनी लॉग",
    "hg": "Citizen Updates aur Alert Log",
    "mg": "Citizen Updates ani Alert Log"
  },
  "Are you satisfied with the repair?": {
    "mr": "दुरुस्तीच्या कामावर तुम्ही समाधानी आहात का?",
    "hi": "क्या आप मरम्मत कार्य से संतुष्ट हैं?",
    "hg": "Kya aap repair ke kaam se satisfied hain?",
    "mg": "Durustichya kamavar tumhi samadhani aahat ka?"
  },
  "Confirming closes the ticket. Disputing immediately reopens the case and alerts the Officer Triage Queue.": {
    "mr": "पुष्टी केल्यास तक्रार बंद होईल. आक्षेप घेतल्यास प्रकरण तात्काळ पुन्हा उघडले जाईल आणि अधिकाऱ्यांना सूचना जाईल.",
    "hi": "पुष्टि करने पर टिकट बंद हो जाएगा। विवाद करने पर मामला तुरंत फिर खुल जाएगा और अधिकारी कतार में अलर्ट जाएगा।",
    "hg": "Confirm karne par ticket close ho jayega. Dispute karne par case turant reopen hokar Officer Queue ko alert bhejega.",
    "mg": "Confirm kelyas takrar band hoil. Dispute kelyas case lagach punha ughdel ani adhikaryanna suchana jail."
  },
  "Dispute & Reopen Case": {
    "mr": "आक्षेप घ्या व पुन्हा उघडा",
    "hi": "विवाद करें व मामला पुनः खोलें",
    "hg": "Dispute aur Reopen Karein",
    "mg": "Dispute karun Punha Ughda"
  },
  "Confirm Resolved & Rate": {
    "mr": "निराकरण निश्चित करून रेटिंग द्या",
    "hi": "समाधान की पुष्टि करें व रेटिंग दें",
    "hg": "Resolved Confirm aur Rate Karein",
    "mg": "Confirm karun Rating Dya"
  },
  "Replay Intro Animation": {
    "mr": "परिचय पुन्हा पहा",
    "hi": "परिचय फिर से देखें",
    "hg": "Intro Phir Se Dekhein",
    "mg": "Intro Punha Paha"
  },
  "Officer Portal Login": {
    "mr": "अधिकारी पोर्टल लॉगिन",
    "hi": "अधिकारी पोर्टल लॉगिन",
    "hg": "Officer Portal Login",
    "mg": "Adhikari Portal Login"
  },
  "Citizen Sign-In": {
    "mr": "नागरिक लॉगिन",
    "hi": "नागरिक साइन-इन",
    "hg": "Citizen Sign-In",
    "mg": "Citizen Login"
  },
  "SENSITIVE • HUMAN ONLY": {
    "mr": "संवेदनशील • केवळ अधिकारी तपासणी",
    "hi": "संवेदनशील • केवल अधिकारी जांच"
  },
  "AUTO-ELIGIBLE": {
    "mr": "त्वरित कार्यवाही पात्र",
    "hi": "त्वरित कार्रवाई योग्य"
  },
  "Historical CSV Corpus": {
    "mr": "ऐतिहासिक तक्रार माहिती संच",
    "hi": "ऐतिहासिक शिकायत डेटा संग्रह",
    "hg": "Historical CSV Corpus",
    "mg": "Aitihasik CSV Sangrah"
  },
  "Resolution Actors": {
    "mr": "निराकरण कर्ते",
    "hi": "निस्तारण कर्ता",
    "hg": "Resolution Actors",
    "mg": "Nivaran Karte"
  },
  "Category Policy Rules": {
    "mr": "श्रेणी धोरण नियम",
    "hi": "श्रेणी नीति नियम",
    "hg": "Category Policy Rules",
    "mg": "Shreni Dhoran Niyam"
  },
  "Citizen Feedback": {
    "mr": "नागरिक अभिप्राय",
    "hi": "नागरिक प्रतिक्रिया",
    "hg": "Citizen Feedback",
    "mg": "Nagrik Abhipray"
  },
  "All 16 Talukas": {
    "mr": "सर्व १६ तालुके",
    "hi": "सभी १६ तालुके"
  },
  "All 20 Departments": {
    "mr": "सर्व २० विभाग",
    "hi": "सभी २० विभाग",
    "hg": "Sabhi 20 Vibhag",
    "mg": "Sarva 20 Vibhag"
  },
  "NewNivaran — Public Agentic Trace & Observability Explorer": {
    "mr": "न्यूनिवारण — सार्वजनिक एजंटिक ट्रेस व निरीक्षण अन्वेषक",
    "hi": "न्यूनिवारण — सार्वजनिक एजेंटिक ट्रेस एवं निरीक्षण एक्सप्लोरर",
    "hg": "NewNivaran — Public Agentic Trace Explorer",
    "mg": "NewNivaran — Public Agentic Trace Explorer"
  },
  "Live agent hand-offs, tool calls, retrieved case IDs, structured outputs, confidence values, policy-gate outcomes, timestamps & action results. Zero personal data or private model reasoning exposed.": {
    "mr": "थेट एजंट हस्तांतरण, साधनांचा वापर, जुनी प्रकरणे, निश्चित धोरण निर्णय, वेळा आणि कृतींचे निकाल. कोणतीही वैयक्तिक माहिती उघड केली जात नाही.",
    "hi": "लाइव एजेंट हैंड-ऑफ़, टूल कॉल, पिछले मामले, आत्मविश्वास मान, नीति-द्वार परिणाम, समय और कार्रवाई परिणाम। कोई निजी जानकारी उजागर नहीं होती।",
    "hg": "Live agent hand-offs, tool calls, retrieved case IDs, confidence aur policy outcomes. Koi personal data expose nahi hota.",
    "mg": "Live agent hand-offs, tool calls, retrieved case IDs, confidence ani policy outcomes. Kontihi vaiktik mahiti ughad hot nahi."
  },
  "Redressal Queue": {
    "mr": "तक्रार निवारण रांग",
    "hi": "शिकायत निवारण कतार",
    "hg": "Redressal Queue",
    "mg": "Takrar Nivaran Queue"
  },
  "Duplicate & SLA Radar": {
    "mr": "दुहेरी प्रकरणे व एसएलए रडार",
    "hi": "डुप्लीकेट एवं एसएलए रडार",
    "hg": "Duplicate aur SLA Radar",
    "mg": "Duplicate ani SLA Radar"
  },
  "District Map & Audit": {
    "mr": "जिल्हा नकाशा व ऑडिट",
    "hi": "जिला मानचित्र एवं ऑडिट",
    "hg": "District Map aur Audit",
    "mg": "Jilha Map ani Audit"
  },
  "Policy Gate Rules": {
    "mr": "धोरण नियम तपासणी",
    "hi": "नीति नियम द्वार",
    "hg": "Policy Gate Rules",
    "mg": "Dhoran Gate Niyam"
  },
  "Settings & Webhooks": {
    "mr": "सेटिंग्ज आणि वेबहुक्स",
    "hi": "सेटिंग्स और वेबहुक्स",
    "hg": "Settings aur Webhooks",
    "mg": "Settings ani Webhooks"
  },
  "Field Worker Sync": {
    "mr": "फील्ड कर्मचारी समन्वय",
    "hi": "फ़ील्ड कर्मचारी समन्वय",
    "hg": "Field Worker Sync",
    "mg": "Field Worker Sync"
  },
  "Officer Command": {
    "mr": "अधिकारी नियंत्रण कक्ष",
    "hi": "अधिकारी कमांड कक्ष",
    "hg": "Officer Command",
    "mg": "Adhikari Command"
  },
  "Citizen Command": {
    "mr": "नागरिक सेवा कक्ष",
    "hi": "नागरिक सेवा कक्ष",
    "hg": "Citizen Command",
    "mg": "Nagrik Command"
  },
  "Open Cloud Trace": {
    "mr": "क्लाउड ट्रेस पहा",
    "hi": "क्लाउड ट्रेस देखें",
    "hg": "Cloud Trace Kholein",
    "mg": "Cloud Trace Ughada"
  },
  "PII Redacted": {
    "mr": "गोपनीय माहिती लपवलेली",
    "hi": "व्यक्तिगत जानकारी छिपाई गई",
    "hg": "PII Redacted",
    "mg": "PII Redacted"
  },
  "Built-in Public Ledger Active": {
    "mr": "अंगभूत सार्वजनिक नोंदवही सक्रिय",
    "hi": "अंतर्निर्मित सार्वजनिक खाता सक्रिय",
    "hg": "Built-in Public Ledger Active",
    "mg": "Built-in Public Ledger Active"
  },
  "Langfuse Connected + Built-in": {
    "mr": "लँगफ्यूज जोडलेले + अंगभूत नोंदवही",
    "hi": "लैंगफ्यूज जुड़ा है + अंतर्निर्मित खाता",
    "hg": "Langfuse Connected + Built-in",
    "mg": "Langfuse Connected + Built-in"
  },
  "LangSmith Connected + Built-in": {
    "mr": "लँगस्मिथ जोडलेले + अंगभूत नोंदवही",
    "hi": "लैंगस्मिथ जुड़ा है + अंतर्निर्मित खाता",
    "hg": "LangSmith Connected + Built-in",
    "mg": "LangSmith Connected + Built-in"
  },
  "CHECK REQUIRED": {
    "mr": "तपासणी आवश्यक",
    "hi": "जांच आवश्यक",
    "hg": "Check Required",
    "mg": "Tapasni Aavashyak"
  },
  "Recovered Case IDs:": {
    "mr": "शोधलेले तक्रार क्रमांक:",
    "hi": "प्राप्त शिकायत आईडी:"
  },
  "Retrieved Case IDs:": {
    "mr": "मिळालेले संदर्भ क्रमांक:",
    "hi": "प्राप्त संदर्भ आईडी:",
    "hg": "Retrieved Case IDs:",
    "mg": "Retrieved Case IDs:"
  },
  "Action Result:": {
    "mr": "कृती निकाल:",
    "hi": "कार्रवाई परिणाम:",
    "hg": "Action Result:",
    "mg": "Action Result:"
  },
  "Policy Rule:": {
    "mr": "धोरण नियम:",
    "hi": "नीति नियम:",
    "hg": "Policy Rule:",
    "mg": "Policy Rule:"
  },
  "Hand-off:": {
    "mr": "हस्तांतरण:",
    "hi": "हस्तांतरण:",
    "hg": "Hand-off:",
    "mg": "Hand-off:"
  },
  "Timestamp:": {
    "mr": "वेळ व दिनांक:",
    "hi": "समय व दिनांक:",
    "hg": "Timestamp:",
    "mg": "Timestamp:"
  },
  "Tools:": {
    "mr": "साधने:",
    "hi": "उपकरण:",
    "hg": "Tools:",
    "mg": "Tools:"
  },
  "No genuine live traces match this filter yet. Submit a grievance from /submit to inspect its full 7-step trace live.": {
    "mr": "या फिल्टरनुसार अद्याप कोणतीही थेट नोंद सापडलेली नाही. ७-टप्प्यांची पूर्ण पडताळणी पाहण्यासाठी /submit वरून तक्रार नोंदवा.",
    "hi": "इस फ़िल्टर से मेल खाने वाला अभी कोई लाइव ट्रेस नहीं है। ७-चरणीय ट्रेस लाइव देखने के लिए /submit से शिकायत दर्ज करें।",
    "hg": "Is filter se match hone wala koi live trace abhi nahi hai. /submit se grievance bhejkar 7-step trace dekhein.",
    "mg": "Ya filter pramane ajun live trace nahiye. /submit varun takrar pathvun 7-step trace paha."
  },
  "Automated": {
    "mr": "स्वयंचलित",
    "hi": "स्वचालित"
  },
  "Human Intervention": {
    "mr": "मानवी हस्तक्षेप",
    "hi": "मानवीय हस्तक्षेप"
  },
  "Duplicate / Fraud / SLA Alert": {
    "mr": "दुबार / बनावट / विलंब सूचना",
    "hi": "डुप्लिकेट / धोखाधड़ी / विलंब अलर्ट"
  },
  "Step-by-step phone OTP authentication & Indian mobile validation": {
    "mr": "टप्प्याटप्प्याने फोन ओटीपी पडताळणी व भारतीय मोबाईल क्रमांक तपासणी",
    "hi": "चरण-दर-चरण फ़ोन ओटीपी प्रमाणीकरण और भारतीय मोबाइल सत्यापन"
  },
  "Valid +91 Indian Mobile": {
    "mr": "वैध +९१ भारतीय मोबाईल क्रमांक",
    "hi": "मान्य +91 भारतीय मोबाइल नंबर",
    "hg": "Valid +91 Indian Mobile",
    "mg": "Valid +91 Indian Mobile"
  },
  "Enter a genuine 10-digit Indian mobile number starting with 6, 7, 8, or 9.": {
    "mr": "कृपया ६, ७, ८ किंवा ९ ने सुरू होणारा अचूक १०-अंकी भारतीय मोबाईल क्रमांक टाका.",
    "hi": "कृपया 6, 7, 8 या 9 से शुरू होने वाला वास्तविक 10-अंकीय भारतीय मोबाइल नंबर दर्ज करें।",
    "hg": "Kripya 6, 7, 8 ya 9 se shuru hone wala asli 10-digit Indian mobile number dalein.",
    "mg": "Kripaya 6, 7, 8 kinwa 9 ne suru honara khara 10-anki Indian mobile number taka."
  },
  "Random, repeated, or non-Indian numbers are not allowed.": {
    "mr": "यादृच्छिक, वारंवार येणारे किंवा परदेशी क्रमांक स्वीकारले जात नाहीत.",
    "hi": "यादृच्छिक, दोहराए गए या गैर-भारतीय नंबर स्वीकार नहीं किए जाते।",
    "hg": "Random, repeated ya foreign numbers allowed nahi hain.",
    "mg": "Random, repeat zalele kinwa pardeshi numbers chalnar nahit."
  },
  "Send Mobile OTP": {
    "mr": "मोबाईल ओटीपी पाठवा",
    "hi": "मोबाइल ओटीपी भेजें",
    "hg": "Mobile OTP Bhejein",
    "mg": "Mobile OTP Pathva"
  },
  "Verify Mobile OTP": {
    "mr": "ओटीपी पडताळा",
    "hi": "ओटीपी सत्यापित करें",
    "hg": "OTP Verify Karein",
    "mg": "OTP Verify Kara"
  },
  "Mobile Verified": {
    "mr": "मोबाईल पडताळणी पूर्ण",
    "hi": "मोबाइल सत्यापित",
    "hg": "Mobile Verified",
    "mg": "Mobile Verified"
  },
  "Please verify your Indian mobile number via OTP first.": {
    "mr": "कृपया आधी ओटीपीद्वारे तुमचा भारतीय मोबाईल क्रमांक पडताळून घ्या.",
    "hi": "कृपया पहले ओटीपी द्वारा अपना भारतीय मोबाइल नंबर सत्यापित करें।",
    "hg": "Kripya pehle OTP se apna Indian mobile number verify karein.",
    "mg": "Kripaya aadhi OTP ne tumcha Indian mobile number verify kara."
  },
  "Open Geo Camera Above Draft": {
    "mr": "मसुद्याच्या वर जिओ कॅमेरा उघडा",
    "hi": "ड्राफ्ट के ऊपर जियो कैमरा खोलें",
    "hg": "Draft ke Upar Geo Camera Kholein",
    "mg": "Draft chya Var Geo Camera Ughada"
  },
  "Every photo & video is stamped with live GPS, taluka, date & time.": {
    "mr": "प्रत्येक फोटो व व्हिडिओवर थेट जीपीएस, तालुका, दिनांक व वेळ नोंदवली जाते.",
    "hi": "प्रत्येक फ़ोटो और वीडियो पर लाइव जीपीएस, तालुका, दिनांक और समय अंकित होता है।",
    "hg": "Har photo aur video par live GPS, taluka, date aur time stamp hota hai.",
    "mg": "Pratyek photo ani video var live GPS, taluka, tarikh ani vel stamp hote."
  },
  "Start Recording (30s)": {
    "mr": "रेकॉर्डिंग सुरू करा (३० से.)",
    "hi": "रिकॉर्डिंग शुरू करें (30 से.)",
    "hg": "Recording Shuru Karein (30s)",
    "mg": "Recording Suru Kara (30s)"
  },
  "Mobile OTP Authentication": {
    "mr": "मोबाईल ओटीपी पडताळणी",
    "hi": "मोबाइल ओटीपी प्रमाणीकरण",
    "hg": "Mobile OTP Verification",
    "mg": "Mobile OTP Verification"
  },
  "Just Speak Your Issue. Watch It Get Solved.": {
    "mr": "फक्त तुमची समस्या बोला, थेट समाधान मिळवा.",
    "hi": "बस अपनी समस्या बोलें, तुरंत समाधान पाएँ।",
    "hg": "Bas Apni Samasya Bolein, Turant Samadhan Payein.",
    "mg": "Fakt Tumchi Adchan Bola, Turant Samadhan Milva."
  },
  "Nanded District Citizen Redressal • Live": {
    "mr": "नांदेड जिल्हा नागरी निवारण • थेट",
    "hi": "नांदेड़ जिला नागरिक निवारण • लाइव",
    "hg": "Nanded Jilha Nagrik Nivaran • Live",
    "mg": "Nanded Jilha Nagrik Nivaran • Live"
  },
  "File Grievance": {
    "mr": "तक्रार नोंदवा",
    "hi": "शिकायत दर्ज करें",
    "hg": "Shikayat Darj Karein",
    "mg": "Takrar Nondva"
  },
  "My Grievances & Drafts": {
    "mr": "माझ्या तक्रारी व मसुदे",
    "hi": "मेरी शिकायतें व ड्राफ्ट",
    "hg": "Meri Shikayatein aur Drafts",
    "mg": "Mazhya Takrari ani Drafts"
  },
  "District Connected": {
    "mr": "सर्व विभाग जोडलेले",
    "hi": "सभी विभाग जुड़े",
    "hg": "Sabhi Vibhag Connected",
    "mg": "Sarva Vibhag Jodlele"
  },
  "Human Review on Sensitive": {
    "mr": "संवेदनशील प्रकरणांवर मानवी तपासणी",
    "hi": "संवेदनशील मामलों पर मानव समीक्षा",
    "hg": "Sensitive Cases par Human Review",
    "mg": "Sensitive Cases var Manavi Tapasni"
  },
  "Department Directory • Click to File Directly": {
    "mr": "विभाग सूची • थेट तक्रारीसाठी क्लिक करा",
    "hi": "विभाग निर्देशिका • सीधे शिकायत हेतु क्लिक करें",
    "hg": "Vibhag Directory • Seedhe Complaint Karein",
    "mg": "Vibhag Yadi • Thet Takrarisathi Click Kara"
  },
  "Citizen Portal • Nanded District": {
    "mr": "नागरिक पोर्टल • नांदेड जिल्हा",
    "hi": "नागरिक पोर्टल • नांदेड़ जिला"
  },
  "Designed for Senior Citizens & Families": {
    "mr": "ज्येष्ठ नागरिक आणि कुटुंबांसाठी सोपे व सुरक्षित",
    "hi": "वरिष्ठ नागरिकों और परिवारों के लिए सरल एवं सुरक्षित"
  },
  "Sign in securely with your 10-digit mobile number and password, or register a free encrypted citizen profile.": {
    "mr": "तुमच्या १०-अंकी मोबाईल क्रमांक आणि पासवर्डने सुरक्षित साइन इन करा, किंवा मोफत व गोपनीय नागरिक खाते नोंदणी करा.",
    "hi": "अपने 10-अंकीय मोबाइल नंबर और पासवर्ड से सुरक्षित साइन इन करें, या निःशुल्क व एन्क्रिप्टेड नागरिक प्रोफ़ाइल पंजीकृत करें।"
  },
  "Senior Citizen Priority (60+)": {
    "mr": "ज्येष्ठ नागरिक प्राधान्य (६०+)",
    "hi": "वरिष्ठ नागरिक प्राथमिकता (60+)"
  },
  "Enable larger text and priority SLA routing for elderly citizens with one tap.": {
    "mr": "एका क्लिकवर ज्येष्ठ नागरिकांसाठी मोठे अक्षर आणि प्राधान्य निवारण सेवा सुरू करा.",
    "hi": "एक क्लिक में वरिष्ठ नागरिकों के लिए बड़े अक्षर और प्राथमिकता निवारण सेवा शुरू करें।"
  },
  "Built for Millions Simultaneously": {
    "mr": "लाखो नागरिक एकाच वेळी वापरू शकतील अशी सक्षम यंत्रणा",
    "hi": "लाखों नागरिकों के एक साथ उपयोग हेतु सक्षम मंच"
  },
  "High-concurrency edge delivery & encrypted vaults protect citizen records even during peak district drives.": {
    "mr": "उच्च-क्षमता प्रणाली व सुरक्षित एन्क्रिप्शनमुळे मोहिमांच्या वेळीही नागरिकांची सर्व माहिती पूर्णपणे सुरक्षित राहते.",
    "hi": "उच्च-क्षमता प्रणाली और सुरक्षित एन्क्रिप्शन से व्यस्त अभियानों में भी नागरिकों का डेटा पूरी तरह सुरक्षित रहता है।"
  },
  "Mobile Number (10 digits)": {
    "mr": "मोबाईल क्रमांक (१० अंक)",
    "hi": "मोबाइल नंबर (10 अंक)"
  },
  "Enter 10-digit mobile number": {
    "mr": "१०-अंकी मोबाईल क्रमांक टाका",
    "hi": "10-अंकीय मोबाइल नंबर दर्ज करें"
  },
  "Enter your account password": {
    "mr": "तुमच्या खात्याचा पासवर्ड टाका",
    "hi": "अपने खाते का पासवर्ड दर्ज करें"
  },
  "Enable Senior Citizen Large Text Mode (60+)": {
    "mr": "ज्येष्ठ नागरिकांसाठी मोठे अक्षर पर्याय सुरू करा (६०+)",
    "hi": "वरिष्ठ नागरिक बड़े अक्षर मोड सक्षम करें (60+)"
  },
  "Full Name": {
    "mr": "पूर्ण नाव",
    "hi": "पूरा नाम"
  },
  "Enter your full name": {
    "mr": "तुमचे पूर्ण नाव लिहा",
    "hi": "अपना पूरा नाम लिखें"
  },
  "Indian Mobile Number (+91)": {
    "mr": "भारतीय मोबाईल क्रमांक (+९१)",
    "hi": "भारतीय मोबाइल नंबर (+91)"
  },
  "10-digit (starts 6-9)": {
    "mr": "१० अंक (६ ते ९ ने सुरू होणारा)",
    "hi": "10 अंक (6-9 से शुरू)"
  },
  "Indian +91 mobile starting with 6, 7, 8, or 9 (no random/repeated digits).": {
    "mr": "६, ७, ८ किंवा ९ ने सुरू होणारा वैध +९१ भारतीय मोबाईल क्रमांक टाका (यादृच्छिक किंवा सारखे अंक चालणार नाहीत).",
    "hi": "6, 7, 8 या 9 से शुरू होने वाला वैध +91 भारतीय मोबाइल नंबर दर्ज करें (यादृच्छिक या दोहराए अंक अमान्य हैं)।"
  },
  "Send OTP": {
    "mr": "ओटीपी पाठवा",
    "hi": "ओटीपी भेजें"
  },
  "Pending OTP": {
    "mr": "ओटीपी पडताळणी बाकी",
    "hi": "ओटीपी सत्यापन बाकी"
  },
  "Enter 6-digit OTP": {
    "mr": "६-अंकी ओटीपी टाका",
    "hi": "6-अंकीय ओटीपी दर्ज करें"
  },
  "Create Password (min 6 characters)": {
    "mr": "पासवर्ड तयार करा (किमान ६ अक्षरे)",
    "hi": "पासवर्ड बनाएँ (न्यूनतम 6 अक्षर)"
  },
  "Create a secure password": {
    "mr": "सुरक्षित पासवर्ड लिहा",
    "hi": "एक सुरक्षित पासवर्ड लिखें"
  },
  "Taluka / Block": {
    "mr": "तालुका / विभाग",
    "hi": "तालुका / ब्लॉक"
  },
  "Preferred Language": {
    "mr": "आवडती भाषा",
    "hi": "पसंदीदा भाषा"
  },
  "मराठी (Marathi)": {
    "mr": "मराठी",
    "hi": "मराठी"
  },
  "हिंदी (Hindi)": {
    "mr": "हिंदी",
    "hi": "हिंदी"
  },
  "Hinglish (Hindi + English)": {
    "mr": "हिंग्लिश (हिंदी + इंग्रजी)",
    "hi": "हिंग्लिश (हिंदी + अंग्रेज़ी)"
  },
  "Minglish (Marathi + English)": {
    "mr": "मिंग्लिश (मराठी + इंग्रजी)",
    "hi": "मिंग्लिश (मराठी + अंग्रेज़ी)"
  },
  "I am a Senior Citizen (60+) — Enable Large Text & Priority Support": {
    "mr": "मी ज्येष्ठ नागरिक आहे (६०+) — मोठे अक्षर व प्राधान्य सेवा सुरू करा",
    "hi": "मैं वरिष्ठ नागरिक हूँ (60+) — बड़े अक्षर व प्राथमिकता सहायता सक्षम करें"
  },
  "Go back": {
    "mr": "मागे जा",
    "hi": "वापस जाएँ"
  },
  "Sign In": {
    "mr": "साइन इन करा",
    "hi": "साइन इन करें"
  },
  "New Citizen Register": {
    "mr": "नवीन नागरिक नोंदणी",
    "hi": "नया नागरिक पंजीकरण"
  },
  "Create Free Citizen Account": {
    "mr": "मोफत नागरिक खाते तयार करा",
    "hi": "निःशुल्क नागरिक खाता बनाएँ"
  },
  "Sign In & Open My Grievances": {
    "mr": "साइन इन करा आणि माझ्या तक्रारी पहा",
    "hi": "साइन इन करें और मेरी शिकायतें देखें"
  },
  "Continue as Guest (No Sign-In Needed)": {
    "mr": "लॉगिन शिवाय पुढे जा",
    "hi": "बिना साइन-इन आगे बढ़ें"
  },
  "Nanded District • Live 24×7": {
    "mr": "नांदेड जिल्हा • २४ तास थेट सेवा",
    "hi": "नांदेड़ जिला • 24×7 लाइव सेवा"
  },
  "Civic Guide": {
    "mr": "नागरी मार्गदर्शक",
    "hi": "नागरिक मार्गदर्शिका"
  },
  "Jago Nagrik Jago": {
    "mr": "जागो नागरिक जागो",
    "hi": "जागो नागरिक जागो"
  },
  "Voice, text, or Geo-Tagged Camera photo/video in 5 languages — opens your draft directly.": {
    "mr": "५ भाषांमध्ये आवाज, मजकूर किंवा जिओ-टॅग कॅमेरा फोटो/व्हिडिओद्वारे थेट तक्रार मसुदा तयार करा.",
    "hi": "5 भाषाओं में आवाज़, टेक्स्ट या जियो-टैग कैमरा फ़ोटो/वीडियो के साथ सीधे अपना शिकायत ड्राफ़्ट खोलें।"
  },
  "Follow live ticket status, department dispatch, SLA progress & confirm resolution with proof.": {
    "mr": "तुमच्या तक्रारीची थेट स्थिती, विभाग कार्यवाही, वेळेची प्रगती पहा व पुराव्यासह निराकरणाची खात्री करा.",
    "hi": "शिकायत की लाइव स्थिति, विभाग कार्रवाई व समय-सीमा देखें और प्रमाण सहित समाधान की पुष्टि करें।"
  },
  "Open the full Nanded District 2D/3D Map, live transparency stats, and citizen redressal hub.": {
    "mr": "नांदेड जिल्ह्याचा संपूर्ण २डी/३डी नकाशा, थेट पारदर्शकता आकडेवारी आणि नागरिक निवारण केंद्र उघडा.",
    "hi": "नांदेड़ जिले का पूरा 2D/3D मानचित्र, लाइव पारदर्शिता आँकड़े और नागरिक निवारण पोर्टल खोलें।"
  },
  "Chat or Speak with NIVA": {
    "mr": "निवाशी बोला किंवा चॅट करा",
    "hi": "निवा से बात या चैट करें"
  },
  "Language switcher": {
    "mr": "भाषा निवडा",
    "hi": "भाषा चुनें"
  },
  "Language selector": {
    "mr": "भाषा निवडा",
    "hi": "भाषा चुनें"
  },
  "Primary Citizen Navigation": {
    "mr": "मुख्य नागरिक मेनू",
    "hi": "मुख्य नागरिक नेविगेशन"
  },
  "Citizen Sign In / Register": {
    "mr": "नागरिक लॉगिन / नोंदणी",
    "hi": "नागरिक साइन-इन / पंजीकरण"
  },
  "Talk or type in Marathi, Hindi, Hinglish, Minglish, or English. Our Intake Agent structures your complaint and asks only what is missing.": {
    "mr": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये बोला किंवा लिहा. तुमची तक्रार सुटसुटीतपणे नोंदवली जाते आणि फक्त आवश्यक माहिती विचारली जाते.",
    "hi": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेज़ी में बोलें या लिखें। आपकी शिकायत व्यवस्थित रूप से तैयार की जाती है और केवल आवश्यक जानकारी पूछी जाती है।"
  },
  "Zero AI auto-closure on sensitive reports. Identity-hiding encryption masks your name and contact end-to-end.": {
    "mr": "संवेदनशील तक्रारी स्वयंचलितपणे बंद केल्या जात नाहीत. गोपनीय एन्क्रिप्शनमुळे तुमचे नाव आणि मोबाईल क्रमांक पूर्णपणे सुरक्षित राहतो.",
    "hi": "संवेदनशील शिकायतें स्वचालित रूप से बंद नहीं की जातीं। गोपनीय एन्क्रिप्शन से आपका नाम और संपर्क पूरी तरह सुरक्षित रहता है।"
  },
  "Follow every agentic step live, inspect why a decision was made, and dispute any closure with one click.": {
    "mr": "प्रत्येक कार्यवाहीचा टप्पा थेट पहा, निर्णय का घेतला हे तपासा आणि गरज असल्यास एका क्लिकवर तक्रार पुन्हा उघडा.",
    "hi": "कार्रवाई के हर चरण को लाइव देखें, निर्णय का कारण समझें और असंतुष्ट होने पर एक क्लिक में पुनः खोलें।"
  },
  "of 0 live cases": {
    "mr": "एकूण ० थेट प्रकरणांपैकी",
    "hi": "कुल 0 लाइव मामलों में से"
  },
  "16 Nanded Talukas": {
    "mr": "१६ नांदेड तालुके",
    "hi": "16 नांदेड़ तालुके"
  },
  "Pause / Resume Scroll": {
    "mr": "थांबवा / सुरू करा",
    "hi": "रोकें / चलाएँ"
  },
  "Pause or resume horizontal scroll": {
    "mr": "आडवी यादी थांबवा किंवा सुरू करा",
    "hi": "क्षैतिज स्क्रॉल रोकें या चलाएँ"
  },
  "Scroll Left": {
    "mr": "डावीकडे पहा",
    "hi": "बाएँ देखें"
  },
  "Scroll Right": {
    "mr": "उजवीकडे पहा",
    "hi": "दाएँ देखें"
  },
  "Scroll departments left": {
    "mr": "विभाग डावीकडे सरकवा",
    "hi": "विभागों को बाएँ सरकाएँ"
  },
  "Scroll departments right": {
    "mr": "विभाग उजवीकडे सरकवा",
    "hi": "विभागों को दाएँ सरकाएँ"
  },
  "Loading departments...": {
    "mr": "विभाग लोड होत आहेत...",
    "hi": "विभाग लोड हो रहे हैं..."
  },
  "Toggle menu": {
    "mr": "मेनू उघडा / बंद करा",
    "hi": "मेनू खोलें / बंद करें"
  },
  "NewNivaran Civic-Tech Platform • Nanded District Civic Grievance Redressal Platform": {
    "mr": "न्यूनिवारण नागरी मंच • नांदेड जिल्हा सार्वजनिक तक्रार निवारण व्यासपीठ",
    "hi": "न्यूनिवारण नागरिक मंच • नांदेड़ जिला जन शिकायत निवारण पोर्टल"
  },
  "Agent 1": {
    "mr": "सहाय्यक १",
    "hi": "सहायक 1"
  },
  "AI Intake Agent": {
    "mr": "तक्रार नोंदणी सहाय्यक",
    "hi": "शिकायत पंजीकरण सहायक"
  },
  "AI Draft": {
    "mr": "स्वयंचलित मसुदा",
    "hi": "स्वचालित ड्राफ़्ट"
  },
  "Attach Photo or Video": {
    "mr": "फोटो किंवा व्हिडिओ जोडा",
    "hi": "फ़ोटो या वीडियो जोड़ें"
  },
  "Attach photo or video": {
    "mr": "फोटो किंवा व्हिडिओ जोडा",
    "hi": "फ़ोटो या वीडियो जोड़ें"
  },
  "Speak Voice Complaint Directly": {
    "mr": "थेट आवाजात तक्रार बोला",
    "hi": "सीधे आवाज़ में शिकायत बोलें"
  },
  "Speak grievance by voice": {
    "mr": "आवाजातून तक्रार सांगा",
    "hi": "आवाज़ द्वारा शिकायत दर्ज करें"
  },
  "Type or tap Mic to speak in Marathi, Hindi, Hinglish, Minglish, or English...": {
    "mr": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये लिहा किंवा माइक दाबून बोला...",
    "hi": "मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेज़ी में लिखें या माइक दबाकर बोलें..."
  },
  "Geo-Tagged Camera (Photo / Video)": {
    "mr": "जिओ-टॅग कॅमेरा (फोटो / व्हिडिओ)",
    "hi": "जियो-टैग कैमरा (फ़ोटो / वीडियो)"
  },
  "Pick Taluka or Nanded City Pin on Map": {
    "mr": "नकाशावर तालुका किंवा नांदेड शहर निवडा",
    "hi": "मानचित्र पर तालुका या नांदेड़ शहर चुनें"
  },
  "Nanded Map": {
    "mr": "नांदेड नकाशा",
    "hi": "नांदेड़ मानचित्र"
  },
  "Nanded Grid": {
    "mr": "नांदेड विभाग",
    "hi": "नांदेड़ क्षेत्र"
  },
  "2D/3D Map": {
    "mr": "२डी / ३डी नकाशा",
    "hi": "2D/3D मानचित्र"
  },
  "Auto-detect department...": {
    "mr": "विभाग आपोआप ओळखला जाईल...",
    "hi": "विभाग स्वतः पहचाना जाएगा..."
  },
  "A concise summary will appear after you send your complaint...": {
    "mr": "तुमची तक्रार पाठवल्यावर येथे संक्षिप्त सारांश दिसेल...",
    "hi": "शिकायत भेजने के बाद यहाँ संक्षिप्त सारांश दिखाई देगा..."
  },
  "Speak or type on the left — your live AI draft updates automatically here as you explain.": {
    "mr": "डाव्या बाजूला बोला किंवा लिहा — तुमचा मसुदा येथे आपोआप तयार होत राहील.",
    "hi": "बाईं ओर बोलें या लिखें — आपका ड्राफ़्ट यहाँ अपने-आप अपडेट होता रहेगा।"
  },
  "No evidence attached yet. Click Geo-Tagged Camera to capture GPS + Date/Time stamped proof, or Attach File to upload.": {
    "mr": "अद्याप कोणताही पुरावा जोडलेला नाही. जीपीएस व वेळ-नोंद असलेला फोटो काढण्यासाठी जिओ-टॅग कॅमेरा वापरा किंवा फाईल जोडा.",
    "hi": "अभी कोई प्रमाण संलग्न नहीं है। जीपीएस व समय-दिनांक युक्त फ़ोटो लेने के लिए जियो-टैग कैमरा खोलें या फ़ाइल अपलोड करें।"
  },
  "Record Voice": {
    "mr": "आवाज रेकॉर्ड करा",
    "hi": "आवाज़ रिकॉर्ड करें"
  },
  "Selected Department": {
    "mr": "निवडलेला विभाग",
    "hi": "चयनित विभाग"
  },
  "Department Selected — Just type or speak your problem and area below.": {
    "mr": "विभाग निवडला आहे — आता खाली तुमची समस्या आणि परिसर लिहा किंवा बोला.",
    "hi": "विभाग चुन लिया गया है — अब नीचे अपनी समस्या और क्षेत्र बोलें या लिखें।"
  },
  "ASR: Whisper-Indic v3 • Live": {
    "mr": "बहुभाषिक आवाज प्रणाली • थेट",
    "hi": "बहुभाषी आवाज़ प्रणाली • लाइव"
  },
  "Ready to record • Choose language & tap button": {
    "mr": "रेकॉर्डिंगसाठी सज्ज • भाषा निवडा आणि बटण दाबा",
    "hi": "रिकॉर्डिंग के लिए तैयार • भाषा चुनें और बटन दबाएँ"
  },
  "Speak clearly about the issue & landmark": {
    "mr": "तुमची समस्या आणि जवळची खूण स्पष्टपणे सांगा",
    "hi": "अपनी समस्या और पास का स्थान स्पष्ट रूप से बताएँ"
  },
  "Speak into your microphone or type your complaint in Marathi, Hindi, Hinglish, Minglish, or English...": {
    "mr": "मायक्रोफोनवर बोला किंवा मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीमध्ये तुमची तक्रार लिहा...",
    "hi": "माइक्रोफ़ोन में बोलें या मराठी, हिंदी, हिंग्लिश, मिंग्लिश या अंग्रेज़ी में अपनी शिकायत लिखें..."
  },
  "Live Speech Capture": {
    "mr": "थेट आवाज नोंद",
    "hi": "लाइव आवाज़ रिकॉर्डिंग"
  },
  "Updates Live While Speaking": {
    "mr": "बोलताच थेट मसुदा तयार होतो",
    "hi": "बोलते समय ड्राफ़्ट स्वतः बनता है"
  },
  "Detected Category & Dept": {
    "mr": "ओळखलेली श्रेणी व विभाग",
    "hi": "पहचानी गई श्रेणी व विभाग"
  },
  "Listening for category...": {
    "mr": "श्रेणी ओळखत आहे...",
    "hi": "श्रेणी पहचानी जा रही है..."
  },
  "Nanded District": {
    "mr": "नांदेड जिल्हा",
    "hi": "नांदेड़ जिला"
  },
  "As you speak, your structured grievance summary appears here automatically...": {
    "mr": "तुम्ही बोलताच तुमचा व्यवस्थित तक्रार सारांश येथे आपोआप दिसेल...",
    "hi": "आपके बोलते ही आपकी शिकायत का सारांश यहाँ अपने-आप दिखाई देगा..."
  },
  "Start speaking or type above to see live AI classification & summary.": {
    "mr": "थेट वर्गीकरण आणि सारांश पाहण्यासाठी वर बोलणे सुरू करा किंवा लिहा.",
    "hi": "लाइव वर्गीकरण व सारांश देखने के लिए ऊपर बोलना शुरू करें या लिखें।"
  },
  "Nanded District (Pick Taluka / City Pin)": {
    "mr": "नांदेड जिल्हा (तालुका किंवा शहर निवडा)",
    "hi": "नांदेड़ जिला (तालुका या शहर चुनें)"
  },
  "Evidence Attached to Draft (": {
    "mr": "मसुद्यात जोडलेले पुरावे (",
    "hi": "ड्राफ़्ट में संलग्न प्रमाण ("
  },
  "Lookup Ticket ID": {
    "mr": "तक्रार क्रमांक शोधा",
    "hi": "शिकायत आईडी खोजें"
  },
  "Pending Lookup": {
    "mr": "तक्रार प्रतीक्षेत",
    "hi": "खोज प्रतीक्षारत"
  },
  "Identity Masked End-to-End": {
    "mr": "तुमची ओळख पूर्णपणे गोपनीय आहे",
    "hi": "आपकी पहचान पूरी तरह गोपनीय है"
  },
  "Enter or select a Ticket ID": {
    "mr": "तक्रार क्रमांक टाका किंवा निवडा",
    "hi": "शिकायत आईडी दर्ज करें या चुनें"
  },
  "Open any grievance directly using its created Track ID.": {
    "mr": "तयार झालेल्या ट्रॅक क्रमांकाद्वारे तुमची कोणतीही तक्रार येथे थेट उघडा.",
    "hi": "बनी हुई ट्रैक आईडी डालकर अपनी कोई भी शिकायत सीधे यहाँ खोलें।"
  },
  "Enter your Track ID": {
    "mr": "तुमचा ट्रॅक क्रमांक टाका",
    "hi": "अपनी ट्रैक आईडी दर्ज करें"
  },
  "Track Grievance ID": {
    "mr": "तक्रार क्रमांक ट्रॅक करा",
    "hi": "शिकायत आईडी ट्रैक करें"
  },
  "Open Ticket": {
    "mr": "तक्रार उघडा",
    "hi": "शिकायत खोलें"
  },
  "Live Field Crew Dispatch": {
    "mr": "थेट फील्ड पथक रवाना माहिती",
    "hi": "लाइव फ़ील्ड दल प्रेषण स्थिति"
  },
  "Summary and attached evidence will appear here.": {
    "mr": "तक्रारीचा सारांश आणि जोडलेले पुरावे येथे दिसतील.",
    "hi": "शिकायत का सारांश और संलग्न प्रमाण यहाँ दिखाई देंगे।"
  },
  "Citizen Summary": {
    "mr": "नागरिक सारांश",
    "hi": "नागरिक सारांश"
  },
  "Resolution Status": {
    "mr": "निराकरण स्थिती",
    "hi": "निस्तारण स्थिति"
  },
  "Back to Tracker": {
    "mr": "ट्रॅकरकडे परत जा",
    "hi": "ट्रैकर पर वापस जाएँ"
  },
  "Dispute & Reopen Grievance": {
    "mr": "तक्रारीवर आक्षेप नोंदवा व पुन्हा उघडा",
    "hi": "आपत्ति दर्ज करें व शिकायत पुनः खोलें"
  },
  "Reason for Dispute": {
    "mr": "पुन्हा उघडण्याचे कारण",
    "hi": "पुनः खोलने का कारण"
  },
  "Issue still leaking / unresolved": {
    "mr": "समस्या अद्याप कायम / न सुटलेली आहे",
    "hi": "समस्या अभी भी बनी हुई / अनसुलझी है"
  },
  "Wrong location patched": {
    "mr": "चुकीच्या ठिकाणी दुरुस्ती केली आहे",
    "hi": "गलत स्थान की मरम्मत की गई है"
  },
  "Describe what is still wrong (Marathi / Hindi / Hinglish / Minglish / English)": {
    "mr": "अद्याप काय समस्या आहे ते सविस्तर लिहा (मराठी / हिंदी / हिंग्लिश / मिंग्लिश / इंग्रजी)",
    "hi": "अभी भी क्या समस्या शेष है, विस्तार से लिखें (मराठी / हिंदी / हिंग्लिश / मिंग्लिश / अंग्रेज़ी)"
  },
  "Describe what remains unresolved...": {
    "mr": "कामात कोणती त्रुटी राहिली आहे ते लिहा...",
    "hi": "बताएँ कि कौन-सा कार्य अभी अधूरा है..."
  },
  "Submit Dispute & Reopen": {
    "mr": "आक्षेप नोंदवून पुन्हा उघडा",
    "hi": "आपत्ति भेजें व पुनः खोलें"
  },
  "Reopening immediately flags": {
    "mr": "पुन्हा उघडल्यास तात्काळ नोंद होते —",
    "hi": "पुनः खोलने पर तुरंत दर्ज होता है —",
    "hg": "Reopen karne par turant flag hota hai —",
    "mg": "Punha ughadlyas tatkal flag hote —"
  },
  "this grievance": {
    "mr": "ही तक्रार",
    "hi": "यह शिकायत",
    "hg": "yah shikayat",
    "mg": "hi takrar"
  },
  "in the Officer Triage Queue and notifies the District Supervisor.": {
    "mr": "वरिष्ठ अधिकाऱ्यांच्या रांगेत पाठवली जाते आणि जिल्हा प्रमुखांना कळवले जाते.",
    "hi": "अधिकारी समीक्षा कतार में भेजी जाती है और जिला पर्यवेक्षक को सूचित किया जाता है।"
  },
  "Confirm Resolution & Rate": {
    "mr": "निराकरणाची पुष्टी करा व अभिप्राय द्या",
    "hi": "समाधान की पुष्टि करें व रेटिंग दें"
  },
  "Your feedback helps Nanded District measure department SLA quality.": {
    "mr": "तुमचा अभिप्राय नांदेड जिल्ह्यातील विभागांच्या कामाची गुणवत्ता सुधारण्यास मदत करतो.",
    "hi": "आपकी प्रतिक्रिया नांदेड़ जिले में विभागों की सेवा गुणवत्ता सुधारने में मदद करती है।"
  },
  "Star rating": {
    "mr": "गुणवत्ता मानांकन",
    "hi": "स्टार रेटिंग"
  },
  "1 star": {
    "mr": "१ तारा",
    "hi": "1 स्टार"
  },
  "2 stars": {
    "mr": "२ तारे",
    "hi": "2 स्टार"
  },
  "3 stars": {
    "mr": "३ तारे",
    "hi": "3 स्टार"
  },
  "4 stars": {
    "mr": "४ तारे",
    "hi": "4 स्टार"
  },
  "5 stars": {
    "mr": "५ तारे",
    "hi": "5 स्टार"
  },
  "Optional feedback": {
    "mr": "ऐच्छिक अभिप्राय",
    "hi": "वैकल्पिक प्रतिक्रिया"
  },
  "Share feedback on how this issue was resolved...": {
    "mr": "तुमच्या समस्येचे निराकरण कसे झाले याबद्दल तुमचा अनुभव लिहा...",
    "hi": "बताएँ कि आपकी समस्या का समाधान कैसा रहा..."
  },
  "Confirm Closed & Return Home": {
    "mr": "पूर्ण झाल्याची खात्री करून मुख्यपृष्ठावर जा",
    "hi": "पूर्ण पुष्टि करें व होम पर लौटें"
  },
  "Loading your grievances...": {
    "mr": "तुमच्या तक्रारी लोड होत आहेत...",
    "hi": "आपकी शिकायतें लोड हो रही हैं..."
  },
  "Active (0)": {
    "mr": "सुरू (०)",
    "hi": "सक्रिय (0)"
  },
  "All (0)": {
    "mr": "सर्व (०)",
    "hi": "सभी (0)"
  },
  "Drafts (0)": {
    "mr": "मसुदे (०)",
    "hi": "ड्राफ़्ट (0)"
  },
  "Resolved (0)": {
    "mr": "सोडवलेले (०)",
    "hi": "समाधानित (0)"
  },
  "Filter department...": {
    "mr": "विभाग शोधा...",
    "hi": "विभाग खोजें..."
  },
  "Search keyword...": {
    "mr": "शोध शब्द टाका...",
    "hi": "खोज शब्द दर्ज करें..."
  },
  "Joined directly from grievance_category_master.csv — Sensitive & Identity-Hiding flags always trigger mandatory Human Officer Review.": {
    "mr": "तक्रार श्रेणी मास्टरमधून थेट जोडलेले नियम — संवेदनशील व गोपनीय प्रकरणांवर नेहमी मानवी अधिकाऱ्यांची तपासणी अनिवार्य असते.",
    "hi": "श्रेणी मास्टर से सीधे जुड़े नियम — संवेदनशील व गोपनीय मामलों की हमेशा मानव अधिकारी द्वारा अनिवार्य समीक्षा की जाती है।"
  },
  "Search synthetic historical records from mock_grievance_history.csv (GET /api/grievances/history).": {
    "mr": "मागील ऐतिहासिक तक्रारींच्या अभिलेखागारातून नोंदी शोधा.",
    "hi": "ऐतिहासिक शिकायत अभिलेखागार से रिकॉर्ड खोजें।"
  },
  "District interactive map": {
    "mr": "जिल्हा संवादी नकाशा",
    "hi": "जिला संवादात्मक मानचित्र"
  },
  "3D Tilted": {
    "mr": "३डी नकाशा",
    "hi": "3D मानचित्र"
  },
  "Reset Tilt": {
    "mr": "कोन पूर्ववत करा",
    "hi": "झुकाव रीसेट करें"
  },
  "Tilt Angle:": {
    "mr": "झुकाव कोन:",
    "hi": "झुकाव कोण:"
  },
  "All Boundaries": {
    "mr": "सर्व सीमा",
    "hi": "सभी सीमाएँ"
  },
  "Highways / Roads": {
    "mr": "महामार्ग व रस्ते",
    "hi": "राजमार्ग व सड़कें"
  },
  "Rivers (Godavari)": {
    "mr": "नद्या (गोदावरी)",
    "hi": "नदियाँ (गोदावरी)"
  },
  "Heatmap": {
    "mr": "उष्णता दर्शक",
    "hi": "हीटमैप"
  },
  "City & Ward Pins": {
    "mr": "शहर व प्रभाग बिंदू",
    "hi": "शहर व वार्ड पिन"
  },
  "1. Select Taluka (16 Talukas)": {
    "mr": "१. तालुका निवडा (१६ तालुके)",
    "hi": "1. तालुका चुनें (16 तालुके)"
  },
  "No Live Cases Yet (0/0)": {
    "mr": "अद्याप थेट तक्रार नाही (०/०)",
    "hi": "अभी कोई लाइव मामला नहीं (0/0)"
  },
  "Speaking • Analyzing Problem...": {
    "mr": "ऐकत आहे • समस्या तपासत आहे...",
    "hi": "सुन रहा है • समस्या की जाँच हो रही है..."
  },
  "NewNivaran — Welcome & Animated Intro": {
    "mr": "न्यूनिवारण — स्वागत व चलायमान परिचय",
    "hi": "न्यूनिवारण — स्वागत एवं एनिमेटेड परिचय",
    "hg": "NewNivaran — Swagat & Animated Parichay",
    "mg": "NewNivaran — Swagat & Animated Parichay"
  },
  "NewNivaran — Citizen Sign-In & Registration": {
    "mr": "न्यूनिवारण — नागरिक लॉगिन व नोंदणी",
    "hi": "न्यूनिवारण — नागरिक साइन-इन एवं पंजीकरण",
    "hg": "NewNivaran — Nagrik Sign-In & Registration",
    "mg": "NewNivaran — Nagrik Sign-In & Nondani"
  },
  "Citizen Sign-In & Registration": {
    "mr": "नागरिक लॉगिन व नोंदणी",
    "hi": "नागरिक साइन-इन एवं पंजीकरण",
    "hg": "Nagrik Sign-In & Registration",
    "mg": "Nagrik Sign-In & Nondani"
  },
  "NewNivaran — Speak Your Grievance": {
    "mr": "न्यूनिवारण — तुमची तक्रार सांगा",
    "hi": "न्यूनिवारण — अपनी शिकायत बताएँ",
    "hg": "NewNivaran — Apni Shikayat Bolein",
    "mg": "NewNivaran — Tumchi Takrar Bola"
  },
  "NewNivaran — Live Voice Capture": {
    "mr": "न्यूनिवारण — थेट आवाज नोंदणी",
    "hi": "न्यूनिवारण — लाइव आवाज़ रिकॉर्डिंग",
    "hg": "NewNivaran — Live Awaaz Recording",
    "mg": "NewNivaran — Thait Awaaz Nondani"
  },
  "NewNivaran — Public Transparency & Department Directory": {
    "mr": "न्यूनिवारण — सार्वजनिक पारदर्शकता व विभाग निर्देशिका",
    "hi": "न्यूनिवारण — सार्वजनिक पारदर्शिता एवं विभाग निर्देशिका",
    "hg": "NewNivaran — Public Transparency & Vibhag Soochi",
    "mg": "NewNivaran — Sarvajanik Pardarshakta & Vibhag Yadi"
  },
  "NewNivaran — Field Evidence Upload": {
    "mr": "न्यूनिवारण — फील्ड पुरावा अपलोड",
    "hi": "न्यूनिवारण — फ़ील्ड प्रमाण अपलोड",
    "hg": "NewNivaran — Field Saboot Upload",
    "mg": "NewNivaran — Field Purava Upload"
  },
  "Evidence Attached to Draft": {
    "mr": "मसुद्यात जोडलेले पुरावे",
    "hi": "ड्राफ़्ट में संलग्न प्रमाण"
  },
  "Upload Repair Evidence & Completion Notes": {
    "mr": "दुरुस्ती पुरावा व काम पूर्णतेच्या नोंदी अपलोड करा",
    "hi": "मरम्मत प्रमाण एवं कार्य पूर्णता टिप्पणी अपलोड करें"
  },
  "Citizen Before Photo (Masked on Sensitive)": {
    "mr": "नागरिकाने दिलेला पूर्वीचा फोटो (संवेदनशील प्रकरणांत गोपनीय)",
    "hi": "नागरिक द्वारा दिया गया पहले का फ़ोटो (संवेदनशील मामलों में गोपनीय)"
  },
  "Loading attachment...": {
    "mr": "जोडपत्र लोड होत आहे...",
    "hi": "संलग्नक लोड हो रहा है..."
  },
  "After Repair / Field Site Images (Direct to Citizen Grievance)": {
    "mr": "दुरुस्तीनंतरचे / कार्यस्थळाचे फोटो (थेट नागरिकांच्या तक्रारीवर)",
    "hi": "मरम्मत के बाद / कार्यस्थल के फ़ोटो (सीधे नागरिक की शिकायत पर)"
  },
  "No field images attached yet": {
    "mr": "अद्याप कार्यस्थळाचे कोणतेही फोटो जोडलेले नाहीत",
    "hi": "अभी कार्यस्थल की कोई छवि संलग्न नहीं की गई है"
  },
  "Choose Site Images (JPG/PNG/WEBP)": {
    "mr": "कार्यस्थळाचे फोटो निवडा (JPG/PNG/WEBP)",
    "hi": "कार्यस्थल की छवियाँ चुनें (JPG/PNG/WEBP)"
  },
  "Capture Geo-Tagged Site Photo": {
    "mr": "जिओ-टॅग केलेला कार्यस्थळाचा फोटो काढा",
    "hi": "जियो-टैग किया गया कार्यस्थल का फ़ोटो लें"
  },
  "Notes Sent Directly to Citizen Grievance": {
    "mr": "थेट नागरिकांच्या तक्रारीवर पाठवल्या जाणाऱ्या नोंदी",
    "hi": "सीधे नागरिक की शिकायत पर भेजी जाने वाली टिप्पणियाँ"
  },
  "Mark Work Order Completed too": {
    "mr": "कामाचा आदेश पूर्ण झाल्याचीही नोंद करा",
    "hi": "कार्य आदेश को भी पूर्ण चिह्नित करें"
  },
  "Attach Directly to Citizen Grievance": {
    "mr": "थेट नागरिकांच्या तक्रारीशी जोडा",
    "hi": "सीधे नागरिक की शिकायत से जोड़ें"
  },
  "Field worker navigation": {
    "mr": "फील्ड कर्मचारी नेव्हिगेशन",
    "hi": "फ़ील्ड कर्मचारी नेविगेशन"
  },
  "Describe work completed or site status for the citizen...": {
    "mr": "नागरिकांसाठी पूर्ण झालेल्या कामाचे किंवा कार्यस्थळाचे वर्णन लिहा...",
    "hi": "नागरिक के लिए पूर्ण हुए कार्य या स्थल की स्थिति का विवरण लिखें..."
  },
  "Road maintenance, potholes, street infrastructure": {
    "mr": "रस्ते देखभाल, खड्डे दुरुस्ती व रस्ता पायाभूत सुविधा",
    "hi": "सड़क रखरखाव, गड्ढे मरम्मत एवं सड़क बुनियादी ढाँचा"
  },
  "Water supply, pipeline leakage, water quality": {
    "mr": "पाणीपुरवठा, जलवाहिनी गळती व पाण्याची गुणवत्ता",
    "hi": "पेयजल आपूर्ति, पाइपलाइन रिसाव एवं जल गुणवत्ता"
  },
  "Waste collection, public cleanliness, drainage cleaning": {
    "mr": "कचरा संकलन, सार्वजनिक स्वच्छता व गटार सफाई",
    "hi": "कचरा संग्रहण, सार्वजनिक स्वच्छता एवं नाली सफाई"
  },
  "Public health facilities, sanitation-related health risks": {
    "mr": "सार्वजनिक आरोग्य सुविधा आणि स्वच्छतेसंबंधी आरोग्य धोके",
    "hi": "सार्वजनिक स्वास्थ्य सुविधाएँ एवं स्वच्छता-संबंधित स्वास्थ्य जोखिम"
  },
  "Streetlights, power supply and electrical hazards": {
    "mr": "पथदिवे, वीज पुरवठा आणि विद्युत सुरक्षा धोके",
    "hi": "स्ट्रीट लाइट, बिजली आपूर्ति एवं विद्युत सुरक्षा खतरे"
  },
  "Land records, certificates and revenue administration": {
    "mr": "जमीन नोंदी, प्रमाणपत्रे आणि महसूल प्रशासन",
    "hi": "भूमि अभिलेख, प्रमाणपत्र एवं राजस्व प्रशासन"
  },
  "Gram panchayat services and rural infrastructure": {
    "mr": "ग्रामपंचायत सेवा आणि ग्रामीण पायाभूत सुविधा",
    "hi": "ग्राम पंचायत सेवाएँ एवं ग्रामीण बुनियादी ढाँचा"
  },
  "Urban civic services, public spaces and municipal assets": {
    "mr": "शहरी नागरी सेवा, सार्वजनिक ठिकाणे व पालिका मालमत्ता",
    "hi": "शहरी नागरिक सेवाएँ, सार्वजनिक स्थान एवं नगर संपत्तियाँ"
  },
  "Women and child welfare service access": {
    "mr": "महिला व बालकल्याण सेवा उपलब्धता",
    "hi": "महिला एवं बाल कल्याण सेवाओं की उपलब्धता"
  },
  "Social welfare scheme access and inclusion": {
    "mr": "सामाजिक कल्याण योजनांचा लाभ व सर्वसमावेशकता",
    "hi": "सामाजिक कल्याण योजनाओं का लाभ एवं समावेशन"
  },
  "Government school facilities and education services": {
    "mr": "शासकीय शाळा सुविधा आणि शिक्षण सेवा",
    "hi": "सरकारी विद्यालय सुविधाएँ एवं शिक्षा सेवाएँ"
  },
  "Public transport stops, bus services and road safety": {
    "mr": "सार्वजनिक वाहतूक थांबे, बस सेवा आणि रस्ता सुरक्षा",
    "hi": "सार्वजनिक परिवहन स्टॉप, बस सेवाएँ एवं सड़क सुरक्षा"
  },
  "Agricultural extension services and input-related grievances": {
    "mr": "कृषी विस्तार सेवा आणि शेती निविष्ठा-संबंधी तक्रारी",
    "hi": "कृषि विस्तार सेवाएँ एवं कृषि सामग्री-संबंधित शिकायतें"
  },
  "Veterinary services and stray/livestock issues": {
    "mr": "पशुवैद्यकीय सेवा आणि भटके प्राणी व पशुधन समस्या",
    "hi": "पशु चिकित्सा सेवाएँ एवं आवारा व पशुधन समस्याएँ"
  },
  "Public distribution system and ration services": {
    "mr": "सार्वजनिक वितरण प्रणाली आणि रेशन सेवा",
    "hi": "सार्वजनिक वितरण प्रणाली एवं राशन सेवाएँ"
  },
  "Public safety concerns requiring authorised review": {
    "mr": "अधिकृत तपासणी आवश्यक असलेल्या सार्वजनिक सुरक्षा तक्रारी",
    "hi": "अधिकृत समीक्षा की आवश्यकता वाली जन सुरक्षा चिंताएँ"
  },
  "Confidential women-safety and harassment-related intake": {
    "mr": "महिला सुरक्षा व छेडछाड-संबंधी तक्रारींची गोपनीय नोंदणी",
    "hi": "महिला सुरक्षा व उत्पीड़न संबंधी शिकायतों का गोपनीय पंजीकरण"
  },
  "Child protection and child-safety referrals": {
    "mr": "बाल संरक्षण व बाल-सुरक्षेसंबंधी तक्रार संदर्भ",
    "hi": "बाल संरक्षण एवं बाल-सुरक्षा संबंधी संदर्भ"
  },
  "Flooding, storm damage and emergency coordination": {
    "mr": "पूरस्थिती, वादळ नुकसान व आपत्कालीन समन्वय",
    "hi": "जलभराव, तूफान क्षति एवं आपातकालीन समन्वय"
  },
  "Cross-department routing, tracking and escalation": {
    "mr": "आंतर-विभागीय समन्वय, ट्रॅकिंग आणि वरिष्ठ पाठपुरावा",
    "hi": "अंतर-विभागीय रूटिंग, ट्रैकिंग एवं उच्च स्तरीय कार्रवाई"
  },
  "Roads and Infrastructure": {
    "mr": "रस्ते व पायाभूत सुविधा",
    "hi": "सड़कें एवं बुनियादी ढाँचा"
  },
  "Potholes / damaged roads": {
    "mr": "खड्डे / खराब रस्ते",
    "hi": "गड्ढे / क्षतिग्रस्त सड़कें"
  },
  "Footpath / sidewalk damage": {
    "mr": "पदपथ / फूटपाथ नुकसान",
    "hi": "फुटपाथ / पैदल मार्ग की क्षति"
  },
  "Water Supply": {
    "mr": "पाणीपुरवठा",
    "hi": "जल आपूर्ति"
  },
  "Pipeline leakage": {
    "mr": "जलवाहिनी गळती",
    "hi": "पाइपलाइन रिसाव"
  },
  "Irregular water supply": {
    "mr": "अनियमित पाणीपुरवठा",
    "hi": "अनियमित जल आपूर्ति"
  },
  "Water quality concern": {
    "mr": "पाण्याच्या गुणवत्तेबाबत तक्रार",
    "hi": "पेयजल गुणवत्ता संबंधी शिकायत"
  },
  "Sanitation and Waste": {
    "mr": "स्वच्छता व कचरा व्यवस्थापन",
    "hi": "स्वच्छता एवं कचरा प्रबंधन"
  },
  "Missed waste collection": {
    "mr": "कचरा संकलन न होणे",
    "hi": "कचरा संग्रहण न होना"
  },
  "Open dumping / litter": {
    "mr": "उघड्यावर कचरा टाकणे / अस्वच्छता",
    "hi": "खुले में कचरा फेंकना / गंदगी"
  },
  "Drainage and Flooding": {
    "mr": "सांडपाणी व पूरस्थिती",
    "hi": "जल निकासी एवं जलभराव"
  },
  "Blocked drainage": {
    "mr": "तुंबलेले सांडपाणी व गटार",
    "hi": "जाम नाली व जल निकासी"
  },
  "Street Lighting and Electricity": {
    "mr": "पथदिवे व वीजपुरवठा",
    "hi": "स्ट्रीट लाइट एवं बिजली"
  },
  "Streetlight not working": {
    "mr": "पथदिवा बंद असणे / सुरू नसणे",
    "hi": "स्ट्रीट लाइट खराब / बंद होना"
  },
  "Exposed wire / electrical hazard": {
    "mr": "उघडी वीज तार / विद्युत धोका",
    "hi": "खुला बिजली का तार / विद्युत खतरा"
  },
  "Public Health Services": {
    "mr": "सार्वजनिक आरोग्य सेवा",
    "hi": "सार्वजनिक स्वास्थ्य सेवाएँ"
  },
  "Public health centre facility issue": {
    "mr": "सार्वजनिक आरोग्य केंद्र सुविधा समस्या",
    "hi": "सार्वजनिक स्वास्थ्य केंद्र सुविधा समस्या"
  },
  "Unsafe public sanitation condition": {
    "mr": "असुरक्षित व अस्वच्छ सार्वजनिक स्वच्छतागृह",
    "hi": "असुरक्षित व अस्वच्छ सार्वजनिक स्वच्छता स्थिति"
  },
  "Revenue and Land Records": {
    "mr": "महसूल व जमीन नोंदी",
    "hi": "राजस्व एवं भूमि अभिलेख"
  },
  "Delayed certificate / record service": {
    "mr": "प्रमाणपत्र किंवा नोंदी मिळण्यास विलंब",
    "hi": "प्रमाणपत्र या अभिलेख सेवा में देरी"
  },
  "Land record correction request": {
    "mr": "जमीन नोंद दुरुस्ती विनंती",
    "hi": "भूमि अभिलेख सुधार अनुरोध"
  },
  "Rural Civic Services": {
    "mr": "ग्रामीण नागरी सेवा",
    "hi": "ग्रामीण नागरिक सेवाएँ"
  },
  "Gram panchayat service issue": {
    "mr": "ग्रामपंचायत सेवेसंबंधी तक्रार",
    "hi": "ग्राम पंचायत सेवा संबंधी शिकायत"
  },
  "Municipal Civic Services": {
    "mr": "नगरपालिका नागरी सेवा",
    "hi": "नगरपालिका नागरिक सेवाएँ"
  },
  "Public park / public space maintenance": {
    "mr": "सार्वजनिक उद्यान व मोकळ्या जागेची देखभाल",
    "hi": "सार्वजनिक पार्क एवं सार्वजनिक स्थान रखरखाव"
  },
  "Women and Child Welfare": {
    "mr": "महिला व बालकल्याण",
    "hi": "महिला एवं बाल कल्याण"
  },
  "Women safety / harassment concern": {
    "mr": "महिला सुरक्षा / छेडछाडीबाबत तक्रार",
    "hi": "महिला सुरक्षा / उत्पीड़न संबंधी शिकायत"
  },
  "Child safety / protection concern": {
    "mr": "बाल सुरक्षा व संरक्षणाबाबत तक्रार",
    "hi": "बाल सुरक्षा एवं संरक्षण संबंधी शिकायत"
  },
  "Social Welfare": {
    "mr": "सामाजिक कल्याण",
    "hi": "सामाजिक कल्याण"
  },
  "Welfare scheme application delay": {
    "mr": "कल्याणकारी योजना अर्जास विलंब",
    "hi": "कल्याणकारी योजना आवेदन में देरी"
  },
  "Education": {
    "mr": "शिक्षण",
    "hi": "शिक्षा"
  },
  "Government school infrastructure issue": {
    "mr": "शासकीय शाळेच्या इमारत व सुविधांची समस्या",
    "hi": "सरकारी स्कूल के बुनियादी ढाँचे की समस्या"
  },
  "Transport": {
    "mr": "परिवहन",
    "hi": "परिवहन"
  },
  "Bus stop / public transport facility issue": {
    "mr": "बस थांबा व सार्वजनिक वाहतूक सुविधेची समस्या",
    "hi": "बस स्टॉप एवं सार्वजनिक परिवहन सुविधा समस्या"
  },
  "Agriculture": {
    "mr": "कृषी",
    "hi": "कृषि"
  },
  "Agricultural extension service request": {
    "mr": "कृषी विस्तार सेवेसाठी विनंती",
    "hi": "कृषि विस्तार सेवा अनुरोध"
  },
  "Irrigation support / canal maintenance": {
    "mr": "सिंचन मदत व कालवा देखभाल",
    "hi": "सिंचाई सहायता एवं नहर रखरखाव"
  },
  "Animal Husbandry": {
    "mr": "पशुसंवर्धन",
    "hi": "पशुपालन"
  },
  "Veterinary service access issue": {
    "mr": "पशुवैद्यकीय सेवा मिळण्याबाबत समस्या",
    "hi": "पशु चिकित्सा सेवा उपलब्धता समस्या"
  },
  "Food and Civil Supplies": {
    "mr": "अन्न व नागरी पुरवठा",
    "hi": "खाद्य एवं नागरिक आपूर्ति"
  },
  "Ration shop service grievance": {
    "mr": "स्वस्त धान्य दुकान सेवेबाबत तक्रार",
    "hi": "राशन दुकान सेवा संबंधी शिकायत"
  },
  "Public Safety": {
    "mr": "सार्वजनिक सुरक्षा",
    "hi": "सार्वजनिक सुरक्षा"
  },
  "Threat / immediate public safety concern": {
    "mr": "धमकी / तातडीची सार्वजनिक सुरक्षा समस्या",
    "hi": "धमकी / तत्काल जन सुरक्षा चिंता"
  },
  "Disaster Management": {
    "mr": "आपत्ती व्यवस्थापन",
    "hi": "आपदा प्रबंधन"
  },
  "Localised flooding / storm damage": {
    "mr": "स्थानिक पूरस्थिती / वादळामुळे नुकसान",
    "hi": "स्थानीय जलभराव / तूफान से क्षति"
  },
  "District Coordination": {
    "mr": "जिल्हा समन्वय",
    "hi": "जिला समन्वय"
  },
  "Complaint routed to wrong department": {
    "mr": "तक्रार चुकीच्या विभागाकडे पाठवली गेली",
    "hi": "शिकायत गलत विभाग को भेजी गई"
  },
  "Repeated unresolved civic issue": {
    "mr": "वारंवार न सुटलेली नागरी समस्या",
    "hi": "बार-बार अनसुलझी नागरिक समस्या"
  },
  "Confidential medical-service access concern": {
    "mr": "गोपनीय वैद्यकीय सेवा मिळण्याबाबत तक्रार",
    "hi": "गोपनीय चिकित्सा सेवा उपलब्धता शिकायत"
  },
  "Submit Proof & Mark Completed": {
    "mr": "पुरावा सादर करा व काम पूर्ण नोंदवा",
    "hi": "प्रमाण जमा करें व कार्य पूर्ण चिह्नित करें"
  },
  "Solve Confirm & Rate Karein": {
    "mr": "निराकरण निश्चित करून रेटिंग द्या",
    "hi": "समाधान की पुष्टि करें व रेटिंग दें"
  },
  "Officer Triage & Redressal Queue": {
    "mr": "अधिकारी वर्गीकरण व तक्रार निवारण रांग",
    "hi": "अधिकारी वर्गीकरण एवं शिकायत निवारण कतार"
  },
  "Duplicate Clusters & Proactive SLA Radar": {
    "mr": "समान तक्रार समूह व सक्रिय वेळ-मर्यादा रडार",
    "hi": "डुप्लिकेट समूह एवं सक्रिय समय-सीमा रडार"
  },
  "District GIS Hotspot Map, Analytics & Global Audit": {
    "mr": "जिल्हा जीआयएस नकाशा, विश्लेषण व संपूर्ण ऑडिट",
    "hi": "जिला जीआईएस मानचित्र, विश्लेषण एवं समग्र ऑडिट"
  },
  "Category Master & Deterministic Policy Gate Rules": {
    "mr": "श्रेणी मास्टर व निश्चित धोरण नियम तक्ता",
    "hi": "श्रेणी मास्टर एवं निश्चित नीति नियम द्वार"
  },
  "Officer Profile, Alerts & Webhook Settings": {
    "mr": "अधिकारी प्रोफाइल, सूचना व वेबहुक सेटिंग्ज",
    "hi": "अधिकारी प्रोफ़ाइल, चेतावनियाँ एवं वेबहुक सेटिंग्स"
  },
  "Sensitive & Masked": {
    "mr": "संवेदनशील व ओळख गोपनीय",
    "hi": "संवेदनशील एवं पहचान गोपनीय"
  },
  "Save & Dispatch Work Order": {
    "mr": "जतन करा व काम आदेश पाठवा",
    "hi": "सहेजें व कार्य आदेश भेजें"
  },
  "Save & Work Order Dispatch Karein": {
    "mr": "जतन करा व काम आदेश पाठवा",
    "hi": "सहेजें व कार्य आदेश भेजें"
  },
  "Dispatch Work Order & Send Alert": {
    "mr": "काम आदेश पाठवा व सूचना द्या",
    "hi": "कार्य आदेश भेजें व चेतावनी दें"
  },
  "Confirm & Dispatch Crew": {
    "mr": "निश्चित करून पथक रवाना करा",
    "hi": "पुष्टि करें व दल रवाना करें"
  },
  "Nanded District Interactive Map & Taluka Selector": {
    "mr": "नांदेड जिल्हा संवादात्मक नकाशा व तालुका निवड",
    "hi": "नांदेड़ जिला इंटरैक्टिव मानचित्र एवं तालुका चयनकर्ता"
  },
  "District civic service & redressal": {
    "mr": "जिल्हा नागरी सेवा व तक्रार निवारण",
    "hi": "जिला नागरिक सेवा एवं शिकायत निवारण"
  },
  "Draft updated. Review the summary on the right and click Confirm & Submit.": {
    "mr": "मसुदा अद्ययावत झाला आहे. उजव्या बाजूचा सारांश तपासा आणि 'तक्रार नोंदवा' वर क्लिक करा.",
    "hi": "ड्राफ़्ट अपडेट हो गया है। दाईं ओर सारांश जांचें और 'पुष्टि करें व दर्ज करें' पर क्लिक करें।"
  },
  "Work Complete & Confirmed": {
    "mr": "काम पूर्ण व निश्चित झाले",
    "hi": "कार्य पूर्ण एवं पुष्ट"
  },
  "Completed & Confirmed": {
    "mr": "पूर्ण व निश्चित केलेले",
    "hi": "पूर्ण एवं पुष्ट"
  },
  "Department & Update": {
    "mr": "विभाग व अद्यतन",
    "hi": "विभाग एवं अपडेट"
  },
  "Department & Action": {
    "mr": "विभाग व कार्यवाही",
    "hi": "विभाग एवं कार्रवाई"
  },
  "SLA Risk & Priority Predictor": {
    "mr": "वेळ-मर्यादा धोका व प्राधान्य अंदाज मॉडेल",
    "hi": "समय-सीमा जोखिम एवं प्राथमिकता पूर्वानुमान मॉडल"
  },
  "Fraud & Duplicate Pair Engine": {
    "mr": "फसवणूक व समान तक्रार शोध प्रणाली",
    "hi": "धोखाधड़ी एवं डुप्लिकेट जाँच इंजन"
  },
  "NIVA 5-Lang Assistant Q&A": {
    "mr": "निवा ५-भाषा सहाय्यक प्रश्नोत्तरे",
    "hi": "निवा 5-भाषा सहायक प्रश्नोत्तरी"
  },
  "NIVA GPU Kinematics & WebGL": {
    "mr": "निवा ३डी हालचाल व ग्राफिक्स प्रणाली",
    "hi": "निवा 3D गति विज्ञान एवं ग्राफिक्स"
  },
  "Case saved & Work Order dispatched to Field Crew!": {
    "mr": "प्रकरण जतन करून फील्ड पथकाकडे कामाचा आदेश पाठवला आहे!",
    "hi": "मामला सहेजा गया और फ़ील्ड दल को कार्य आदेश भेजा गया!"
  },
  "Nanded District Live GIS Map (16 Talukas & City Pins)": {
    "mr": "नांदेड जिल्हा थेट नकाशा (१६ तालुके व शहर खुणा)",
    "hi": "नांदेड़ जिला लाइव जीआईएस मानचित्र (16 तालुके एवं शहर पिन)"
  },
  "Bina-form voice & text intake • Marathi / Hindi / Hinglish / Minglish / English": {
    "mr": "विना-फॉर्म आवाज व मजकूर नोंदणी • मराठी / हिंदी / हिंग्लिश / मिंग्लिश / इंग्रजी",
    "hi": "बिना-फ़ॉर्म आवाज़ व संदेश पंजीकरण • मराठी / हिंदी / हिंग्लिश / मिंग्लिश / अंग्रेज़ी"
  },
  "SH-78 Junction Ward": {
    "mr": "राज्य महामार्ग-७८ जंक्शन प्रभाग",
    "hi": "राज्य मार्ग-78 जंक्शन वार्ड"
  },
  "North Plateau & Renuka Devi Zone": {
    "mr": "उत्तर पठार व रेणुका देवी विभाग",
    "hi": "उत्तरी पठार एवं रेणुका देवी क्षेत्र"
  },
  "District HQ & Municipal City": {
    "mr": "जिल्हा मुख्यालय व महानगरपालिका शहर",
    "hi": "जिला मुख्यालय एवं नगर निगम शहर"
  },
  "Central Commercial & Civic Hub": {
    "mr": "मध्य व्यावसायिक व नागरी केंद्र",
    "hi": "केंद्रीय व्यावसायिक एवं नागरिक केंद्र"
  },
  "North Ring Road & Colleges": {
    "mr": "उत्तर रिंग रोड व महाविद्यालय परिसर",
    "hi": "उत्तरी रिंग रोड एवं महाविद्यालय क्षेत्र"
  },
  "Old City & Heritage Core": {
    "mr": "जुने शहर व ऐतिहासिक मुख्य भाग",
    "hi": "पुराना शहर एवं ऐतिहासिक केंद्र"
  },
  "Civil Hospital & Bus Corridor": {
    "mr": "जिल्हा रुग्णालय व बस स्थानक मार्ग",
    "hi": "सिविल अस्पताल एवं बस मार्ग"
  },
  "APMC Market & Trade Zone": {
    "mr": "कृषी उत्पन्न बाजार समिती व व्यापार क्षेत्र",
    "hi": "कृषि मंडी समिति एवं व्यापार क्षेत्र"
  },
  "Outer Ring & Industrial Zone": {
    "mr": "बाह्य रिंग रोड व औद्योगिक वसाहत",
    "hi": "बाहरी रिंग रोड एवं औद्योगिक क्षेत्र"
  },
  "Central Market & Civic Ward": {
    "mr": "मध्य बाजार व नागरी प्रभाग",
    "hi": "मध्य बाज़ार एवं नागरिक वार्ड"
  },
  "Taluka HQ & Municipal Core": {
    "mr": "तालुका मुख्यालय व नगर केंद्र",
    "hi": "तालुका मुख्यालय एवं नगर केंद्र"
  },
  "Taluka HQ & Market": {
    "mr": "तालुका मुख्यालय व बाजारपेठ",
    "hi": "तालुका मुख्यालय एवं बाज़ार"
  },
  "Southern HQ & SH-104": {
    "mr": "दक्षिण मुख्यालय व राज्य महामार्ग-१०४",
    "hi": "दक्षिणी मुख्यालय एवं राज्य मार्ग-104"
  },
  "NEWNIVARAN GEO-EVIDENCE • APPROX. TALUKA GPS & LIVE TIME STAMP": {
    "mr": "न्यूनिवारण भौगोलिक पुरावा • अंदाजे तालुका जीपीएस व थेट वेळ नोंद",
    "hi": "न्यूनिवारण भू-स्थान प्रमाण • अनुमानित तालुका जीपीएस व लाइव समय मुहर"
  },
  "NEWNIVARAN VERIFIED GEO-EVIDENCE • LIVE GPS & TIME STAMP": {
    "mr": "न्यूनिवारण सत्यापित भौगोलिक पुरावा • थेट जीपीएस व वेळ नोंद",
    "hi": "न्यूनिवारण सत्यापित भू-स्थान प्रमाण • लाइव जीपीएस व समय मुहर"
  },
  "Ask NIVA (Chat & Speak)": {
    "mr": "निवाला विचारा (संवाद व आवाज)",
    "hi": "निवा से पूछें (चैट एवं आवाज़)"
  },
  "Step guide & personal data scope": {
    "mr": "प्रत्येक पायरीची मदत व वैयक्तिक माहिती मर्यादा",
    "hi": "चरण-दर-चरण मार्गदर्शिका एवं निजी डेटा सीमा"
  },
  "Open Telegram Bot": {
    "mr": "टेलिग्राम बॉट उघडा",
    "hi": "टेलीग्राम बॉट खोलें"
  },
  "Link Telegram Bot": {
    "mr": "टेलिग्राम बॉट जोडा",
    "hi": "टेलीग्राम बॉट जोड़ें"
  },
  "Verify your own phone once on Telegram, then click Send OTP:": {
    "mr": "टेलिग्रामवर एकदा तुमचा मोबाईल क्रमांक तपासून मग 'ओटीपी पाठवा' दाबा:",
    "hi": "टेलीग्राम पर एक बार अपना मोबाइल नंबर सत्यापित करें, फिर 'ओटीपी भेजें' दबाएँ:"
  },
  "Open / Edit Profile": {
    "mr": "प्रोफाइल पहा / संपादित करा",
    "hi": "प्रोफ़ाइल खोलें / संपादित करें"
  },
  "Edit User Profile": {
    "mr": "वापरकर्ता प्रोफाइल संपादित करा",
    "hi": "उपयोगकर्ता प्रोफ़ाइल संपादित करें"
  },
  "Save Profile": {
    "mr": "प्रोफाइल जतन करा",
    "hi": "प्रोफ़ाइल सहेजें"
  },
  "Guest Citizen": {
    "mr": "अतिथी नागरिक",
    "hi": "अतिथि नागरिक"
  },
  "Profile updated!": {
    "mr": "प्रोफाइल अद्ययावत झाले!",
    "hi": "प्रोफ़ाइल अपडेट हो गई!"
  },
  "Languages": {
    "mr": "भाषा निवडा",
    "hi": "भाषाएँ"
  },
  "Visual Theme": {
    "mr": "दृश्य थीम निवडा",
    "hi": "थीम चुनें"
  },
  "Account & Preferences": {
    "mr": "खाते व प्राधान्ये",
    "hi": "खाता व प्राथमिकताएँ"
  }
};
  const PHRASE_KEYS = Object.keys(PHRASES).sort((a, b) => b.length - a.length);
  const WORD_MAPS = {
    mr: {"a": "एक", "an": "एक", "the": "", "and": "आणि", "or": "किंवा", "of": "चे", "in": "मध्ये", "to": "साठी", "for": "साठी", "from": "कडून", "on": "वर", "at": "येथे", "by": "द्वारे", "with": "सह", "without": "शिवाय", "is": "आहे", "are": "आहेत", "was": "होते", "were": "होते", "be": "असेल", "not": "नाही", "no": "नाही", "all": "सर्व", "any": "कोणतेही", "more": "अधिक", "new": "नवीन", "your": "तुमचे", "you": "तुम्ही", "our": "आमचे", "my": "माझे", "this": "हे", "that": "ते", "here": "येथे", "now": "आता", "only": "फक्त", "yet": "अद्याप", "will": "होईल", "can": "शकता", "must": "आवश्यक", "how": "कसे", "what": "काय", "why": "का", "when": "कधी", "where": "कुठे", "if": "जर", "as": "प्रमाणे", "its": "त्याचे", "has": "आहे", "have": "आहेत", "been": "झाले", "into": "मध्ये", "after": "नंतर", "before": "पूर्वी", "about": "बाबत", "also": "तसेच", "under": "अंतर्गत", "across": "सर्वत्र", "until": "पर्यंत", "every": "प्रत्येक", "each": "प्रत्येक", "one": "एक", "two": "दोन", "three": "तीन", "four": "चार", "five": "पाच", "six": "सहा", "zero": "शून्य", "per": "प्रति", "via": "द्वारे", "yes": "होय", "off": "बंद", "back": "मागे", "home": "मुख्यपृष्ठ", "open": "उघडा", "close": "बंद", "closed": "बंद", "next": "पुढील", "previous": "मागील", "first": "पहिले", "last": "शेवटचे", "above": "वर", "below": "खालील", "both": "दोन्ही", "other": "इतर", "same": "समान", "such": "असे", "real": "खरे", "time": "वेळ", "day": "दिवस", "days": "दिवस", "hour": "तास", "hours": "तास", "minute": "मिनिट", "minutes": "मिनिटे", "today": "आज", "week": "आठवडा", "month": "महिना", "year": "वर्ष", "live": "थेट", "current": "सध्याचे", "latest": "ताजे", "total": "एकूण", "count": "संख्या", "score": "गुण", "rate": "रेटिंग द्या", "risk": "धोका", "high": "उच्च", "medium": "मध्यम", "low": "कमी", "critical": "अतिगंभीर", "urgent": "तातडीचे", "pending": "प्रलंबित", "active": "सक्रिय", "inactive": "निष्क्रिय", "ready": "तयार", "loading": "लोड होत आहे", "saving": "जतन होत आहे", "saved": "जतन केलेले", "save": "जतन करा", "edit": "संपादन", "editable": "संपादनीय", "update": "अद्ययावत करा", "updated": "अद्ययावत केले", "updates": "अद्यतने", "delete": "हटवा", "remove": "काढा", "clear": "स्पष्ट", "reset": "रीसेट करा", "refresh": "ताजे करा", "search": "शोधा", "filter": "गाळणी", "filters": "गाळण्या", "select": "निवडा", "selected": "निवडलेले", "choose": "निवडा", "pick": "निवडा", "apply": "लागू करा", "submit": "सबमिट करा", "submitted": "नोंदवले", "send": "पाठवा", "sent": "पाठवले", "confirm": "निश्चित करा", "confirmed": "निश्चित", "cancel": "रद्द करा", "show": "दाखवा", "hide": "लपवा", "view": "पहा", "see": "पहा", "check": "तपासा", "verify": "पडताळा", "verified": "सत्यापित", "unverified": "असत्यापित", "upload": "अपलोड करा", "uploaded": "अपलोड केले", "attach": "जोडा", "attached": "जोडलेले", "attachment": "जोडपत्र", "attachments": "जोडपत्रे", "photo": "फोटो", "photos": "फोटो", "image": "प्रतिमा", "images": "प्रतिमा", "file": "नोंदवा", "click": "क्लिक करा", "tap": "टॅप करा", "enter": "टाका", "type": "लिहा", "speak": "बोला", "spoken": "बोललेले", "talk": "बोला", "listen": "ऐका", "listening": "ऐकत आहे", "record": "नोंद", "recording": "रेकॉर्डिंग", "start": "सुरू करा", "stop": "थांबवा", "again": "पुन्हा", "resume": "पुन्हा सुरू करा", "retry": "पुन्हा प्रयत्न करा", "export": "निर्यात", "download": "डाउनलोड", "copy": "कॉपी करा", "share": "सामायिक करा", "menu": "मेनू", "navigation": "नेव्हिगेशन", "toggle": "बदला", "theme": "थीम", "themes": "थीम्स", "light": "प्रकाश", "dark": "गडद", "language": "भाषा", "marathi": "मराठी", "hindi": "हिंदी", "hinglish": "हिंग्लिश", "minglish": "मिंग्लिश", "english": "इंग्रजी", "senior": "ज्येष्ठ नागरिक", "mode": "मोड", "text": "मजकूर", "voice": "आवाज", "audio": "ध्वनी", "microphone": "मायक्रोफोन", "mic": "माइक", "transcript": "लिप्यंतर", "chat": "संवाद", "message": "संदेश", "messages": "संदेश", "reply": "उत्तर", "question": "प्रश्न", "answer": "उत्तर", "details": "तपशील", "detail": "तपशील", "summary": "सारांश", "description": "वर्णन", "notes": "नोंदी", "note": "नोंद", "reason": "कारण", "reasoning": "तर्क", "explain": "स्पष्ट करा", "explainability": "स्पष्टीकरण", "evidence": "पुरावा", "proof": "पुरावा", " precedents": "मागील उदाहरणे", "precedents": "मागील उदाहरणे", "similar": "समान", "duplicate": "समान", "duplicates": "समान प्रकरणे", "cluster": "समूह", "clusters": "समूह", "group": "गट", "groups": "गट", "grouped": "एकत्रित", "incident": "घटना", "incidents": "घटना", "hotspot": "मुख्य केंद्र", "heatmap": "उष्णता नकाशा", "radar": "रडार", "alert": "सूचना", "alerts": "सूचना", "notification": "सूचना", "notifications": "सूचना", "email": "ईमेल", "phone": "फोन", "mobile": "मोबाईल", "number": "क्रमांक", "name": "नाव", "full": "पूर्ण", "user": "वापरकर्ता", "account": "खाते", "profile": "प्रोफाइल", "password": "पासवर्ड", "login": "लॉगिन", "logout": "बाहेर पडा", "sign": "साइन", "signed": "स्वाक्षरीत", "register": "नोंदणी करा", "registration": "नोंदणी", "auth": "प्रमाणीकरण", "secure": "सुरक्षित", "security": "सुरक्षा", "privacy": "गोपनीयता", "private": "खाजगी", "protected": "संरक्षित", "protection": "संरक्षण", "confidential": "गोपनीय", "sensitive": "संवेदनशील", "identity": "ओळख", "hidden": "लपवलेले", "masked": "गोपनीय", "unmask": "ओळख पहा", "vault": "तिजोरी", "encrypted": "एन्क्रिप्टेड", "encryption": "एन्क्रिप्शन", "audit": "ऑडिट", "ledger": "नोंदवही", "chain": "साखळी", "hash": "हॅश", "integrity": "अखंडता", "log": "नोंद", "logs": "नोंदी", "trace": "ट्रेस", "traces": "ट्रेस नोंदी", "span": "नोंद", "spans": "नोंदी", "session": "सत्र", "citizen": "नागरिक", "citizens": "नागरिक", "officer": "अधिकारी", "officers": "अधिकारी", "supervisor": "पर्यवेक्षक", "admin": "प्रशासक", "liaison": "समन्वयक", "worker": "कामगार", "crew": "पथक", "field": "फील्ड", "team": "पथक", "staff": "कर्मचारी", "employee": "कर्मचारी", "human": "मानवी", "humans": "मानव", "review": "तपासणी", "reviewer": "समीक्षक", "portal": "पोर्टल", "command": "कमांड", "center": "केंद्र", "centre": "केंद्र", "dashboard": "डॅशबोर्ड", "queue": "रांग", "triage": "वर्गीकरण", "analytics": "विश्लेषण", "directory": "निर्देशिका", "settings": "सेटिंग्ज", "policy": "धोरण", "rule": "नियम", "rules": "नियम", "gate": "द्वार", "master": "मुख्य", "deterministic": "निश्चित", "mandatory": "अनिवार्य", "strictly": "कडकपणे", "blocked": "तुंबलेले", "allowed": "परवानगी", "auto": "स्वयंचलित", "automatic": "स्वयंचलित", "automated": "स्वयंचलित", "autonomous": "स्वायत्त", "agent": "एजंट", "agents": "एजंट्स", "agentic": "एजंटिक", "assistant": "सहाय्यक", "ai": "एआय", "model": "मॉडेल", "pipeline": "पाईपलाईन", "confidence": "खात्री", "sentiment": "भावना", "priority": "प्राधान्य", "urgency": "तातडी", "severity": "तीव्रता", "status": "स्थिती", "stage": "टप्पा", "step": "पायरी", "progress": "प्रगती", "history": "इतिहास", "timeline": "वेळापत्रक", "sla": "एसएलए", "deadline": "अंतिम मुदत", "breach": "उल्लंघन", "overdue": "मुदतबाह्य", "escalate": "वरिष्ठांकडे पाठवा", "escalated": "वरिष्ठांकडे पाठवले", "escalation": "वरिष्ठ पातळी", "grievance": "तक्रार", "grievances": "तक्रारी", "complaint": "तक्रार", "complaints": "तक्रारी", "ticket": "तक्रार", "tickets": "तक्रारी", "case": "प्रकरण", "cases": "प्रकरणे", "report": "तक्रार", "reports": "तक्रारी", "problem": "समस्या", "problems": "समस्या", "issue": "समस्या", "issues": "समस्या", "draft": "मसुदा", "drafts": "मसुदे", "intake": "नोंदणी", "category": "श्रेणी", "categories": "श्रेण्या", "subcategory": "उपश्रेणी", "department": "विभाग", "departments": "विभाग", "dept": "विभाग", "work": "काम", "order": "आदेश", "orders": "आदेश", "task": "काम", "tasks": "कामे", "assign": "नेमा", "assigned": "नेमलेले", "assignee": "नियुक्त अधिकारी", "dispatch": "पाठवा", "dispatched": "पाठवले", "accepted": "स्वीकारले", "resolved": "सोडवलेले", "resolution": "निवारण", "redressal": "निवारण", "complete": "पूर्ण", "completed": "पूर्ण झाले", "completion": "पूर्णता", "repair": "दुरुस्ती", "dispute": "वाद", "disputed": "पुन्हा उघडलेले", "reopen": "पुन्हा उघडा", "reopened": "पुन्हा उघडलेले", "feedback": "अभिप्राय", "rating": "रेटिंग", "satisfied": "समाधानी", "webhook": "वेबहुक", "webhooks": "वेबहुक्स", "sync": "थेट जोडणी", "synced": "जोडलेले", "stream": "थेट प्रवाह", "api": "एपीआय", "public": "सार्वजनिक", "transparency": "पारदर्शकता", "district": "जिल्हा", "city": "शहर", "town": "गावात", "rural": "ग्रामीण", "municipal": "नगरपालिका", "location": "ठिकाण", "locations": "ठिकाणे", "locality": "परिसर", "area": "परिसर", "ward": "प्रभाग", "wards": "प्रभाग", "landmark": "जवळची खूण", "taluka": "तालुका", "talukas": "तालुके", "map": "नकाशा", "pin": "पिन", "pins": "पिन्स", "grid": "जाळे", "layer": "थर", "layers": "थर", "tilt": "झुकवा", "flat": "सपाट", "relief": "त्रिमितीय", "explode": "वेगळे करा", "join": "जोडा", "border": "सीमा", "borders": "सीमा", "boundary": "सीमा", "boundaries": "सीमा", "river": "नदी", "rivers": "नद्या", "highway": "महामार्ग", "highways": "महामार्ग", "rail": "रेल्वे", "railway": "रेल्वे", "road": "रस्ता", "roads": "रस्ते", "water": "पाणी", "supply": "पुरवठा", "leak": "गळती", "leakage": "गळती", "drain": "गटार", "drainage": "सांडपाणी", "waste": "कचरा", "garbage": "कचरा", "sanitation": "स्वच्छता", "toilet": "शौचालय", "electricity": "वीज", "power": "वीज", "wire": "तार", "streetlight": "पथदिवा", "pothole": "खड्डा", "potholes": "खड्डे", "damaged": "खराब", "broken": "तुटलेले", "exposed": "उघडे", "dirty": "घाण", "school": "शाळा", "health": "आरोग्य", "hospital": "रुग्णालय", "clinic": "दवाखाना", "ration": "रेशन", "certificate": "प्रमाणपत्र", "pension": "पेन्शन", "bus": "बस", "transport": "परिवहन", "agriculture": "कृषी", "flood": "पूर", "storm": "वादळ", "disaster": "आपत्ती", "police": "पोलीस", "safety": "सुरक्षा", "women": "महिला", "child": "बाल", "harassment": "छेडछाड", "revenue": "महसूल", "education": "शिक्षण", "animal": "पशू", "food": "अन्न", "social": "सामाजिक", "justice": "न्याय", "cell": "कक्ष", "unit": "युनिट", "hub": "केंद्र", "zone": "विभाग", "sector": "विभाग", "corridor": "मार्ग", "north": "उत्तर", "south": "दक्षिण", "east": "पूर्व", "west": "पश्चिम", "central": "मध्य", "old": "जुने", "market": "बाजार", "bazaar": "बाजार", "junction": "जंक्शन", "circle": "सर्कल", "belt": "पट्टा", "village": "गाव", "commercial": "व्यावसायिक", "residential": "निवासी", "industrial": "औद्योगिक", "planned": "नियोजित", "civic": "नागरी", "core": "मुख्य भाग", "heritage": "वारसा", "colleges": "महाविद्यालये", "ring": "कडी", "park": "उद्यान", "garden": "बाग", "forest": "वन", "plateau": "पठार", "historic": "ऐतिहासिक", "fort": "किल्ला", "upland": "उंचवटा", "confluence": "संगम", "gateway": "प्रवेशद्वार", "transit": "वाहतूक", "entry": "प्रवेश", "growth": "विकास", "hello": "नमस्कार", "welcome": "स्वागत आहे", "please": "कृपया", "thank": "धन्यवाद", "thanks": "धन्यवाद", "help": "मदत", "support": "मदत", "error": "त्रुटी", "failed": "अयशस्वी", "success": "यशस्वी", "warning": "इशारा", "info": "माहिती", "list": "यादी", "table": "तक्ता", "page": "पृष्ठ", "button": "बटण", "form": "फॉर्म", "forms": "फॉर्म", "instant": "तात्काळ", "fast": "वेगवान", "smart": "स्मार्ट", "simple": "सोपे", "easy": "सोपे", "safe": "सुरक्षित", "free": "मोफत", "optional": "ऐच्छिक", "required": "आवश्यक", "invalid": "अवैध", "valid": "वैध", "found": "सापडले", "missing": "गहाळ", "none": "काही नाही", "empty": "रिकामे", "matched": "जुळलेले", "matching": "जुळणारे", "detected": "ओळखलेले", "proposed": "सुचवलेले", "connected": "जोडलेले", "offline": "ऑफलाइन", "online": "ऑनलाइन", "server": "सर्व्हर", "database": "डेटाबेस", "data": "माहिती", "personal": "वैयक्तिक", "actor": "कर्ता", "action": "कृती", "actions": "कृती", "decision": "निर्णय", "decisions": "निर्णय", "outcome": "निकाल", "result": "निकाल", "results": "निकाल", "percent": "टक्के", "avg": "सरासरी", "average": "सरासरी", "compliance": "अनुपालन", "target": "लक्ष्य", "accountability": "जबाबदारी", "accountable": "जबाबदार", "fair": "न्याय्य", "bias": "पक्षपात", "guest": "अतिथी", "continue": "पुढे जा", "create": "तयार करा", "manage": "व्यवस्थापन करा", "track": "ट्रॅक करा", "tracking": "ट्रॅकिंग", "tracker": "ट्रॅकर", "inspect": "तपासा", "monitor": "निरीक्षण करा", "watch": "पहा", "follow": "अनुसरण करा", "solve": "सोडवा", "resolve": "सोडवा", "filed": "नोंदवले", "filing": "नोंदणी", "separate": "स्वतंत्र", "quick": "जलद", "global": "जागतिक", "local": "स्थानिक", "official": "अधिकृत", "authorized": "अधिकृत", "authorised": "अधिकृत", "timestamp": "वेळ", "date": "तारीख", "id": "आयडी", "code": "कोड", "key": "कळ", "token": "टोकन", "role": "भूमिका", "scope": "व्याप्ती", "route": "पाठवा", "routed": "पाठवले", "routing": "वाटप", "redirect": "पुनर्निर्देशन", "overview": "आढावा", "insights": "माहिती", "metrics": "आकडेवारी", "stats": "आकडेवारी", "idle": "निष्क्रिय", "busy": "व्यस्त", "available": "उपलब्ध", "unavailable": "अनुपलब्ध", "enabled": "सुरू", "disabled": "बंद", "allow": "परवानगी द्या", "block": "रोखा", "denied": "नाकारले", "access": "प्रवेश", "contact": "संपर्क", "address": "पत्ता", "channel": "माध्यम", "whatsapp": "व्हॉट्सॲप", "sms": "एसएमएस", "probe": "तपासणी", "run": "चालवा", "test": "चाचणी", "preferences": "पसंती", "guide": "मार्गदर्शक", "notice": "सूचना", "platform": "व्यासपीठ", "system": "प्रणाली", "network": "नेटवर्क", "cloud": "क्लाउड", "web": "वेब", "site": "स्थळ", "need": "गरज", "needs": "गरज आहे", "clearly": "स्पष्टपणे", "naturally": "सहजपणे", "directly": "थेट", "automatically": "आपोआप", "instantly": "तात्काळ", "go": "जा", "return": "परत जा", "exit": "बाहेर", "left": "डावीकडे", "right": "उजवीकडे", "up": "वर", "down": "खाली", "top": "शीर्ष", "bottom": "तळाशी", "newnivaran": "न्यूनिवारण", "sahayak": "सहाय्यक", "nanded": "नांदेड", "ardhapur": "अर्धापूर", "mudkhed": "मुदखेड", "bhokar": "भोकर", "biloli": "बिलोली", "degloor": "देगलूर", "kandhar": "कंधार", "loha": "लोहा", "naigaon": "नायगाव", "hadgaon": "हदगाव", "kinwat": "किनवट", "mahur": "माहूर", "dharmabad": "धर्माबाद", "umri": "उमरी", "himayatnagar": "हिमायतनगर", "mukhed": "मुखेड", "hingoli": "हिंगोली", "yavatmal": "यवतमाळ", "parbhani": "परभणी", "latur": "लातूर", "telangana": "तेलंगणा", "karnataka": "कर्नाटक", "godavari": "गोदावरी", "penganga": "पैनगंगा", "vazirabad": "वजीराबाद", "cidco": "सिडको", "taroda": "तरोडा", "itwara": "इतवारा", "shivaji": "शिवाजी", "nagar": "नगर", "anand": "आनंद", "bhagya": "भाग्य", "gokul": "गोकुळ", "ganesh": "गणेश", "kautha": "कौठा", "waghala": "वाघाळा", "asarjan": "असरजन", "vishnu": "विष्णू", "mondha": "मोंढा", "malegaon": "मालेगाव", "airport": "विमानतळ", "maharashtra": "महाराष्ट्र", "gis": "जीआयएस", "langgraph": "लँगग्राफ", "chains": "साखळ्या", "tamper": "छेडछाड", "evident": "अभेद्य", "tamper-evident": "छेडछाड-अभेद्य", "notify": "सूचना द्या", "auto-notify": "आपोआप सूचना", "pre-breach": "उल्लंघनपूर्व", "explorer": "अन्वेषक", "sha-256": "एसएचए-२५६", "sha": "एसएचए", "pdf": "पीडीएफ", "ui": "यूआय", "url": "यूआरएल", "otp": "ओटीपी", "gps": "जीपीएस", "accept": "स्वीकारा", "accessing": "प्रवेश करत आहे", "acquiring": "मिळवत आहे", "actors": "कर्ते", "add": "जोडा", "administration": "प्रशासन", "aes": "एईएस", "age": "वय", "agreement": "करार", "agricultural": "कृषी", "alongside": "सोबत", "already": "आधीच", "alt": "पर्यायी", "always": "नेहमी", "am": "आहे", "analyze": "तपासा", "android": "अँड्रॉइड", "animated": "चलायमान", "animation": "चलायमान चित्र", "another": "दुसरा", "anytime": "कधीही", "apis": "सेवा", "app": "ॲप", "appear": "दिसेल", "appears": "दिसते", "application": "अर्ज", "approve": "मंजूर करा", "archive": "संग्रह", "arrow": "बाण", "ask": "विचारा", "asks": "विचारतो", "asr": "आवाज ओळख", "assessment": "मूल्यमापन", "asset": "मालमत्ता", "assets": "मालमत्ता", "assignment": "नेमणूक", "assisted": "सहाय्यित", "audited": "तपासलेले", "aurora": "उषा", "authenticated": "प्रमाणित", "awaiting": "प्रतीक्षेत", "awakening": "जागृती", "badge": "बिल्ला", "bar": "पट्टी", "bars": "पट्ट्या", "benchmark": "मानदंड", "blind": "गुप्त", "blocks": "थांबवते", "box": "चौकट", "brand": "ओळख", "broadcast": "प्रसारित करा", "built": "तयार केलेले", "calibration": "संतुलन", "camera": "कॅमेरा", "canal": "कालवा", "capture": "घ्या", "captured": "घेतलेले", "card": "कार्ड", "cards": "कार्ड्स", "cat": "श्रेणी", "cause": "कारण", "cells": "कक्ष", "certificates": "प्रमाणपत्रे", "chained": "साखळीबद्ध", "change": "बदला", "character": "व्यक्तिरेखा", "characters": "अक्षरे", "charter": "सनद", "charters": "सनदा", "checking": "तपासत आहे", "civil": "नागरी", "classification": "वर्गीकरण", "classifier": "वर्गीकरण मॉडेल", "cleaning": "सफाई", "cleanliness": "स्वच्छता", "closes": "बंद करते", "closure": "बंद करणे", "collection": "संकलन", "common": "नेहमीचे", "concern": "समस्या", "concerns": "समस्या", "concise": "संक्षिप्त", "concurrency": "एकाचवेळी क्षमता", "condition": "स्थिती", "configuration": "रचना", "configure": "नियोजित करा", "configured": "नियोजित", "confirmation": "पुष्टीकरण", "confirming": "पुष्टी करत आहे", "consolidate": "एकत्र करा", "conversational": "संवादात्मक", "cookie": "कुकी", "coordinates": "स्थान अक्षांश-रेखांश", "coordination": "समन्वय", "copied": "कॉपी केले", "corpus": "माहिती संग्रह", "correction": "दुरुस्ती", "could": "शकले", "covered": "समाविष्ट", "cross": "आंतर-विभागीय", "csv": "सीएसव्ही", "cuda": "जीपीयू", "customer": "नागरिक", "daily": "दैनिक", "damage": "नुकसान", "dataset": "माहिती संच", "daylight": "दिवस प्रकाश", "deadlines": "अंतिम मुदती", "decrypt": "डीक्रिप्ट करा", "delay": "विलंब", "delayed": "विलंबित", "delivery": "वितरण", "demo": "नमुना", "dense": "सखोल", "describe": "वर्णन करा", "designed": "तयार केलेले", "detect": "ओळखा", "detection": "ओळख", "detector": "शोधक", "development": "विकास", "device": "उपकरण", "digit": "अंक", "digits": "अंक", "direct": "थेट", "discovery": "शोध", "dispatches": "पाठवते", "dispatching": "पाठवत आहे", "display": "दाखवा", "disputing": "वाद नोंदवत आहे", "distribution": "वितरण", "does": "करते का", "domain": "क्षेत्र", "door": "दरवाजा", "drives": "चालवते", "drops": "कमी", "due": "अपेक्षित", "dumping": "कचरा टाकणे", "dup": "दुहेरी", "during": "दरम्यान", "duty": "कर्तव्य", "dynamic": "थेट बदलणारे", "earlier": "पूर्वीचे", "economy": "बचत", "edge": "किनार", "elderly": "ज्येष्ठ", "electrical": "विद्युत", "eligible": "पात्र", "eligibility": "पात्रता", "else": "इतर", "emerald": "पाचू", "emergency": "आपत्कालीन", "enable": "सुरू करा", "encoding": "सांकेतिक", "end": "शेवट", "endpoint": "सेवा केंद्र", "enforced": "लागू केलेले", "engine": "प्रणाली", "engineering": "अभियांत्रिकी", "enough": "पुरेसे", "ensemble": "संयुक्त मॉडेल", "entries": "नोंदी", "environment": "वातावरण", "estimated": "अंदाजित", "evaluation": "मूल्यमापन", "even": "तरीही", "event": "घटना", "evidence-only": "फक्त-पुराव्यासाठी", "exact": "अचूक", "example": "उदाहरण", "examples": "उदाहरणे", "expected": "अपेक्षित", "expose": "उघड करा", "extension": "विस्तार", "external": "बाह्य", "facilities": "सुविधा", "facility": "सुविधा", "fallback": "पर्यायी व्यवस्था", "families": "कुटुंबे", "feature": "वैशिष्ट्य", "features": "वैशिष्ट्ये", "feed": "नोंदी", "final": "अंतिम", "fix": "दुरुस्त करा", "fixed": "दुरुस्त", "flag": "सूचना चिन्ह", "flagged": "चिन्हांकित", "flags": "सूचना चिन्हे", "flip": "उलटवा", "flooding": "पूरस्थिती", "focus": "लक्ष", "folders": "संचयिका", "font": "अक्षर आकार", "footpath": "पदपथ", "forever": "कायम", "forward": "पुढे", "fraud": "फसवणूक", "fresh": "ताजे", "gap": "फरक", "gaps": "उणीवा", "gates": "द्वारे", "gcm": "सुरक्षा कूट", "generated": "तयार केलेले", "genuine": "खरा", "geo": "भौगोलिक", "geo-tag": "भौगोलिक-खूण", "geo-tagged": "जिओ-टॅग", "geo-photo": "जिओ-फोटो", "geo-proof": "जिओ-पुरावा", "get": "मिळवा", "give": "द्या", "glass": "काच", "governing": "नियंत्रक", "government": "सरकारी", "gpu": "जीपीयू", "gram": "ग्राम", "guard": "संरक्षक", "guarded": "संरक्षित", "guards": "रक्षण करते", "guided": "मार्गदर्शित", "guidelines": "नियम", "hand": "हात", "handle": "हाताळा", "handles": "हाताळते", "handoff": "हस्तांतरण", "handoffs": "हस्तांतरणे", "hand-offs": "हस्तांतरणे", "hazard": "धोका", "hazards": "धोके", "head": "मुख्य", "header": "शीर्ष पट्टी", "headers": "शीर्षके", "healthcheck": "आरोग्य तपासणी", "held": "रोखलेले", "helps": "मदत करते", "hiding": "लपवणे", "historical": "ऐतिहासिक", "hmac": "सुरक्षा कूट", "hold": "थांबवा", "holdout": "चाचणी", "holistic": "सर्वसमावेशक", "horizontal": "आडवे", "host": "यजमान", "hover": "माउस न्या", "husbandry": "पशुपालन", "hybrid": "संयुक्त", "icon": "आयकॉन", "icons": "आयकॉन्स", "identity-hiding": "ओळख-लपवलेली", "immediate": "तातडीने", "immediately": "तात्काळ", "impact": "परिणाम", "improvement": "सुधारणा", "includes": "समाविष्ट आहे", "inclusion": "समावेश", "indexed": "नोंदवलेले", "indexing": "नोंदणी", "indic": "भारतीय भाषा", "indigo": "निळा", "individual": "स्वतंत्र", "inference": "अनुमान", "infrastructure": "पायाभूत सुविधा", "initial": "प्रारंभिक", "initialize": "सुरू करा", "injection": "हल्ला", "input": "माहिती", "inside": "आत", "inspection": "तपासणी", "inspector": "निरीक्षक", "instruction": "सूचना", "instructions": "सूचना", "integrated": "जोडलेले", "intent": "उद्देश", "intents": "उद्देश्य", "interactive": "संवादात्मक", "intro": "परिचय", "irregular": "अनियमित", "irrigation": "सिंचन", "isolation": "वेगळेपण", "it": "ते", "items": "घटक", "jago": "जागो", "joined": "जोडलेले", "judge": "परीक्षक", "jurisdiction": "कार्यक्षेत्र", "just": "फक्त", "justification": "स्पष्टीकरण", "keeping": "ठेवत आहे", "keyed": "कूटबद्ध", "keyword": "मुख्य शब्द", "kinematics": "हालचाल प्रणाली", "known": "ज्ञात", "label": "खूण", "land": "जमीन", "lang": "भाषा", "langfuse": "लँगफ्यूज", "langsmith": "लँगस्मिथ", "languages": "भाषा", "large": "मोठे", "larger": "अधिक मोठे", "launch": "सुरू करा", "layout": "मांडणी", "leaking": "गळती होत आहे", "learned": "शिकलेले", "legal": "कायदेशीर", "level": "पातळी", "lighting": "प्रकाशव्यवस्था", "likely": "संभाव्य", "limit": "मर्यादा", "link": "दुवा", "linked": "जोडलेले", "litter": "कचरा", "livestock": "पशुधन", "load": "लोड करा", "loaded": "लोड झाले", "localised": "स्थानिक", "localized": "स्थानिक", "located": "स्थित", "locked": "निश्चित", "logged": "नोंदवलेले", "logo": "चिन्ह", "look": "पहा", "lookup": "शोध", "loop": "चक्र", "lower": "खालचा", "macro": "एकूण", "made": "केलेले", "magnifier": "भिंग", "magnifying": "मोठे करणारे", "main": "मुख्य", "maintenance": "देखभाल", "make": "बनवा", "management": "व्यवस्थापन", "mapping": "नकाशा जोडणी", "mark": "खूण करा", "masking": "ओळख लपवणे", "masks": "लपवते", "match": "जुळणारे", "matches": "जुळते", "matrix": "तक्ता", "max": "कमाल", "may": "शकते", "mean": "सरासरी", "measure": "मोजमाप", "mechanism": "प्रणाली", "medical": "वैद्यकीय", "meet": "भेटा", "member": "सदस्य", "members": "सदस्य", "memory": "स्मृती", "mesh": "जाळी", "meta": "मुख्य", "method": "पद्धत", "metric": "मापदंड", "midnight": "मध्यरात्र", "millions": "लाखो", "min": "किमान", "missed": "चुकलेले", "ml": "मशीन लर्निंग", "mock": "नमुना", "models": "मॉडेल्स", "motion": "हालचाल", "multi": "बहु", "multi-output": "बहु-उत्पादन", "nagrik": "नागरिक", "nameplate": "नावफलक", "nav": "नेव्हिगेशन", "nearby": "जवळचे", "needed": "आवश्यक", "never": "कधीही नाही", "newly": "नवीनच", "niva": "निवा", "nodal": "मुख्य", "non": "न", "non-operational": "निष्क्रिय", "normal": "सामान्य", "notifies": "सूचना देते", "numbers": "क्रमांक", "observability": "निरीक्षण क्षमता", "once": "एकदा", "opening": "उघडत आहे", "opens": "उघडते", "operational": "कार्यरत", "option": "पर्याय", "options": "पर्याय", "out": "बाहेर", "outbox": "पाठवलेले", "output": "निष्कर्ष", "outputs": "निष्कर्ष", "overlap": "ओव्हरलॅप", "owner": "मालक", "pack": "संच", "pair": "जोडी", "panchayat": "पंचायत", "panel": "पॅनेल", "partial": "अंशतः", "partially": "अंशतः", "past": "मागील", "pause": "थांबवा", "paused": "थांबवलेले", "peak": "शिखर", "permanently": "कायमचे", "phrase": "वाक्य", "pii": "वैयक्तिक माहिती", "pinned": "टाचलेले", "placeholder": "नमुना", "plaque": "फलक", "play": "चालवा", "policy-gate": "धोरण-द्वार", "poor": "खराब", "portrait": "छायाचित्र", "positive": "सकारात्मक", "possible": "शक्य", "pre": "पूर्व", "pre-selected": "आधीच निवडलेला", "precedent": "मागील उदाहरण", "predictions": "अंदाज", "predictive": "अंदाज बांधणारे", "predictor": "अंदाज मॉडेल", "preferred": "पसंतीचे", "preserved": "जतन केलेले", "preserving": "जतन करत आहे", "pressure": "दबाव", "preview": "पूर्वदृश्य", "primary": "मुख्य", "prior": "मागील", "priorities": "प्राधान्यक्रम", "prioritized": "प्राधान्य दिलेले", "proactive": "सक्रिय", "process": "प्रक्रिया", "processing": "प्रक्रिया सुरू आहे", "prompt": "सूचना", "protect": "संरक्षण करा", "provided": "दिलेले", "provider": "पुरवठादार", "pulse": "स्पंदन", "quality": "दर्जा", "queues": "रांगा", "rag": "संदर्भ प्रणाली", "raised": "नोंदवले", "rated": "रेट केले", "raw": "कच्चा", "rbac": "भूमिका नियंत्रण", "read": "वाचा", "real-time": "थेट", "received": "मिळाले", "recent": "अलीकडील", "recommend": "शिफारस करा", "recommended": "शिफारस केलेले", "recorded": "नोंदवलेले", "records": "नोंदी", "redacted": "लपवलेले", "redirected": "वळवलेले", "reduce": "कमी करा", "reference": "संदर्भ", "referrals": "शिफारशी", "region": "प्रदेश", "regular": "नियमित", "regularized": "नियंत्रित", "reject": "नाकारा", "rejected": "नाकारलेले", "related": "संबंधित", "relevant": "संबंधित", "reliability": "विश्वसनीयता", "remaining": "शिल्लक", "remains": "राहते", "remote": "दूरस्थ", "reopening": "पुन्हा उघडत आहे", "reopens": "पुन्हा उघडते", "repeated": "वारंवार", "replay": "पुन्हा पहा", "reported": "नोंदवलेले", "reporter": "तक्रारदार", "request": "विनंती", "requiring": "आवश्यक असलेले", "responsible": "जबाबदार", "rest": "विश्रांती", "restoring": "पुन्हा आणत आहे", "retained": "जतन केलेले", "retake": "पुन्हा घ्या", "retrieved": "प्राप्त केलेले", "revalidate": "पुनः पडताळा", "rich": "समृद्ध", "risks": "धोके", "root": "मूळ", "routine": "नेहमीचे", "router": "मार्गदर्शक", "row": "ओळ", "rows": "ओळी", "saffron": "भगवा", "sample": "नमुना", "sanitizer": "शुद्धीकर", "scale": "प्रमाण", "scam": "फसवणूक", "scan": "तपासणी", "scanning": "तपासत आहे", "scenario": "परिस्थिती", "scheme": "योजना", "schemes": "योजना", "scoped": "मर्यादित", "scores": "गुण", "script": "लिपी", "scroll": "स्क्रोल", "searchable": "शोधण्यायोग्य", "securely": "सुरक्षितपणे", "seed": "प्रारंभिक माहिती", "segment": "विभाग", "selector": "निवड", "semantics": "अर्थ", "sensitivity": "संवेदनशीलता", "service": "सेवा", "services": "सेवा", "shader": "ग्राफिक्स प्रणाली", "shift": "बदला", "shop": "दुकान", "short": "लहान", "sidebar": "बाजूची पट्टी", "sidewalk": "पदपथ", "silent": "मूक", "similarity": "समानता", "simultaneously": "एकाच वेळी", "single": "एकटे", "size": "आकार", "slash": "पर्याय", "smooth": "सुलभ", "smoothly": "सहजपणे", "so": "म्हणून", "source": "स्रोत", "space": "जागा", "spaces": "जागा", "spam": "स्पॅम", "speaking": "बोलत आहे", "speech": "आवाज", "speed": "वेग", "ssrf": "सुरक्षा संरक्षण", "stale": "जुने", "stamped": "मुद्रित", "star": "तारा", "stars": "तारे", "startup": "सुरुवात", "state": "स्थिती", "states": "स्थिती", "sticker": "स्टिकर", "still": "अजूनही", "stops": "थांबे", "store": "साठवण", "stray": "भटके", "street": "रस्ता", "streetlights": "पथदिवे", "strict": "कडक", "string": "मजकूर", "strip": "पट्टी", "structural": "रचनात्मक", "structured": "संरचित", "structures": "संरचना", "studio": "स्टुडिओ", "submission": "नोंदणी", "submissions": "नोंदण्या", "sunrise": "सूर्योदय", "supervisors": "पर्यवेक्षक", "supplies": "पुरवठा", "supporting": "सहाय्यक", "switch": "बदला", "switcher": "निवडक", "synthetic": "नमुना", "tab": "टॅब", "tagline": "घोषवाक्य", "tagged": "नोंदवलेले", "tech": "तंत्रज्ञान", "threat": "धमकी", "thresholds": "मर्यादा", "title": "शीर्षक", "tool": "साधन", "tools": "साधने", "trained": "प्रशिक्षित", "training": "प्रशिक्षण", "trigger": "सुरू करा", "triggers": "सुरू करते", "trust": "विश्वास", "truth": "मूळ नियम", "two-wheeler": "दुचाकी", "unable": "असमर्थ", "unauthorized": "अनधिकृत", "unauthorised": "अनधिकृत", "understand": "समजून घ्या", "unified": "एकत्रित", "unmasked": "ओळख उघड", "unresolved": "न सोडवलेले", "unsafe": "असुरक्षित", "unsatisfied": "असमाधानी", "upper": "वरील", "urban": "शहरी", "use": "वापरा", "users": "वापरकर्ते", "using": "वापरून", "vaults": "तिजोऱ्या", "verdict": "निर्णय", "verification": "पडताळणी", "veterinary": "पशुवैद्यकीय", "video": "व्हिडिओ", "videocam": "व्हिडिओ कॅमेरा", "videos": "व्हिडिओ", "vigilance": "दक्षता", "visible": "दृश्यमान", "visual": "दृश्य", "volume": "आवाज", "warnings": "इशारे", "way": "मार्ग", "webgl": "जीपीयू ग्राफिक्स", "website": "वेबसाइट", "welfare": "कल्याण", "while": "असताना", "whisper": "आवाज ओळख", "wide": "रुंद", "women-safety": "महिला-सुरक्षा", "workbench": "कार्यकक्ष", "workers": "कामगार", "working": "कार्यरत", "works": "कामे", "workspace": "कार्यक्षेत्र", "wrong": "चुकीचे", "xss": "सुरक्षा संरक्षण", "near": "जवळ", "residents": "रहिवासी", "scheduled": "नियोजित", "visit": "भेट", "around": "सुमारे", "advisory": "सूचना", "requires": "आवश्यक आहे", "roof": "छत", "did": "केले", "point": "ठिकाण", "path": "मार्ग", "seating": "बसण्याची जागा", "roadside": "रस्त्याकडेला", "information": "माहिती", "there": "तिथे", "supplied": "पुरवलेला", "unusual": "असामान्य", "section": "विभाग", "several": "अनेक", "take": "घ्या", "place": "जागा", "arrange": "व्यवस्था करा", "workflow": "कार्यप्रवाह", "restricted": "मर्यादित", "walking": "चालणे", "uneven": "असमतल", "referral": "संदर्भ", "referred": "पाठवले", "overflowing": "ओसंडून वाहणारे", "rainfall": "पाऊस", "minor": "किरकोळ", "classroom": "वर्गखोली", "morning": "सकाळी", "lane": "गल्ली", "benefit": "लाभ", "washroom": "स्वच्छतागृह", "functioning": "कार्यरत", "properly": "योग्यरित्या", "pipe": "पाईप", "flowing": "वाहणारे", "onto": "वर", "difficult": "अवघड", "pedestrians": "पादचारी", "schedule": "वेळापत्रक", "beyond": "पलीकडे", "period": "कालावधी", "rain": "पाऊस", "being": "होत आहे", "cleaned": "स्वच्छ केलेले", "plot": "भूखंड", "drinking": "पिण्याचे", "household": "घरगुती", "collected": "गोळा केलेले", "beneficiary": "लाभार्थी", "community": "समुदाय", "few": "काही", "continuously": "सतत", "colour": "रंग", "residence": "निवासस्थान", "tiles": "फरश्या", "loose": "सैल", "receiving": "मिळत आहे", "indicated": "दर्शवले", "belongs": "संबंधित", "developed": "विकसित", "wheelers": "दुचाकी/चारचाकी", "swerving": "वळण घेणे", "me": "मला", "through": "मार्फत", "farmers": "शेतकरी", "functional": "कार्यान्वित", "waiting": "प्रतीक्षेत", "fan": "पंखा", "shelter": "निवारा", "stagnating": "साचलेले", "nights": "रात्री", "reaching": "पोहोचत आहे", "accumulating": "साचत आहे", "dumped": "टाकलेला", "cable": "केबल", "hanging": "लोंबकळणारी", "smell": "दुर्गंधी", "recurred": "पुन्हा उद्भवले", "heavy": "मुसळधार", "waterlogging": "पाणी साचणे", "vehicle": "वाहन", "surface": "पृष्ठभाग", "approach": "जोडरस्ता", "contain": "समाविष्ट", "incorrect": "चुकीचे", "board": "फलक", "response": "प्रतिसाद", "guidance": "मार्गदर्शन", "correcting": "दुरुस्ती", "associated": "संबंधित", "backend": "बॅकएंड", "desk": "कक्ष", "office": "कार्यालय", "wai": "वाई", "islapur": "इस्लापूर", "pimparkhed": "पिंपरखेड", "thara": "थारा", "mughat": "मुघाट", "takli": "टाकळी", "kuntur": "कुंतूर", "lahan": "लाहाण", "narsi": "नरसी", "gunj": "गुंज", "dhanora": "धानोरा", "sonkhed": "सोनखेड", "malgund": "मालगुंड", "kinhi": "किन्ही", "jamb": "जांब", "ravi": "रावी", "bahadarpura": "बहादुरपुरा", "pathrad": "पाथराड", "tamsa": "तामसा", "pangri": "पांगरी", "babulgaon": "बाबुळगाव", "karkheli": "करखेली", "hanegaon": "हनेगाव", "barad": "बारड", "shirur": "शिरूर", "rui": "रुई", "sindhi": "सिंधी", "pota": "पोटा", "wazirabad": "वजीराबाद", "anjankhed": "अंजनखेड", "administrative": "प्रशासकीय", "apmc": "कृषी उत्पन्न बाजार समिती", "arterial": "मुख्य मार्ग", "bank": "तीर", "devi": "देवी", "feeder": "फीडर", "housing": "गृहनिर्माण", "hq": "मुख्यालय", "khairgaon": "खैरगाव", "mid": "मध्य", "outer": "बाह्य", "renuka": "रेणुका", "riverbank": "नदीकाठ", "rotate": "फिरवा", "sh": "राज्य महामार्ग", "southern": "दक्षिण", "southernmost": "दक्षिणेकडील टोक", "trade": "व्यापार", "approx": "अंदाजे", "browser": "ब्राउझर", "permission": "परवानगी", "picker": "निवडक", "rec": "रेकॉर्डिंग", "secs": "सेकंद", "stamp": "नोंद", "reviewable": "पुनरावलोकनयोग्य", "explanation": "स्पष्टीकरण", "ids": "क्रमांक", "conf": "खात्री", "patched": "दुरुस्त केलेले", "too": "सुद्धा", "window": "खिडकी", "en": "इंग्रजी", "true": "होय", "false": "नाही", "i": "मी", "resend": "पुन्हा पाठवा", "indian": "भारतीय", "random": "यादृच्छिक", "expand": "मोठे करा", "fullscreen": "पूर्ण स्क्रीन", "shrink": "लहान करा", "expires": "कालबाह्य होते", "v3": "आवृत्ती ३", "jpg": "जेपीजी", "png": "पीएनजी", "webp": "वेबपी", "intervention": "हस्तक्षेप", "authentication": "पडताळणी", "mobile otp authentication": "मोबाईल ओटीपी पडताळणी", "aloud": "मोठ्याने", "architecture": "रचना", "balanced": "संतुलित", "cosine": "कोसाइन", "hardware": "हार्डवेअर", "retrieval": "शोध", "structuring": "मांडणी", "synthesis": "संश्लेषण", "vector": "सदिश", "submitting": "सबमिट करत आहे", "retains": "कायम ठेवते", "leading": "प्रमुख"},
    hi: {"a": "एक", "an": "एक", "the": "", "and": "और", "or": "या", "of": "का", "in": "में", "to": "को", "for": "के लिए", "from": "से", "on": "पर", "at": "पर", "by": "द्वारा", "with": "के साथ", "without": "बिना", "is": "है", "are": "हैं", "was": "था", "were": "थे", "be": "हो", "not": "नहीं", "no": "नहीं", "all": "सभी", "any": "कोई भी", "more": "अधिक", "new": "नया", "your": "आपका", "you": "आप", "our": "हमारा", "my": "मेरा", "this": "यह", "that": "वह", "here": "यहाँ", "now": "अभी", "only": "केवल", "yet": "अभी तक", "will": "होगा", "can": "सकते", "must": "अनिवार्य", "how": "कैसे", "what": "क्या", "why": "क्यों", "when": "कब", "where": "कहाँ", "if": "यदि", "as": "जैसे", "its": "इसका", "has": "है", "have": "हैं", "been": "हुआ", "into": "में", "after": "के बाद", "before": "पहले", "about": "के बारे में", "also": "भी", "under": "के अधीन", "across": "भर में", "until": "तक", "every": "हर", "each": "प्रत्येक", "one": "एक", "two": "दो", "three": "तीन", "four": "चार", "five": "पांच", "six": "छह", "zero": "शून्य", "per": "प्रति", "via": "द्वारा", "yes": "हाँ", "off": "बंद", "back": "वापस", "home": "होम", "open": "खुला", "close": "बंद", "closed": "बंद", "next": "अगला", "previous": "पिछला", "first": "पहला", "last": "आखिरी", "above": "ऊपर", "below": "नीचे", "both": "दोनों", "other": "अन्य", "same": "समान", "such": "ऐसे", "real": "वास्तविक", "time": "समय", "day": "दिन", "days": "दिन", "hour": "घंटा", "hours": "घंटे", "minute": "मिनट", "minutes": "मिनट", "today": "आज", "week": "सप्ताह", "month": "महीना", "year": "साल", "live": "लाइव", "current": "वर्तमान", "latest": "नवीनतम", "total": "कुल", "count": "गिनती", "score": "स्कोर", "rate": "रेट करें", "risk": "जोखिम", "high": "उच्च", "medium": "मध्यम", "low": "कम", "critical": "अतिगंभीर", "urgent": "तत्काल", "pending": "लंबित", "active": "सक्रिय", "inactive": "निष्क्रिय", "ready": "तैयार", "loading": "लोड हो रहा है", "saving": "सहेजा जा रहा है", "saved": "सहेजा गया", "save": "सहेजें", "edit": "संपादन", "editable": "संपादन योग्य", "update": "अपडेट करें", "updated": "अपडेट हुआ", "updates": "अपडेट", "delete": "हटाएं", "remove": "हटाएं", "clear": "स्पष्ट", "reset": "रीसेट करें", "refresh": "रिफ्रेश करें", "search": "खोजें", "filter": "फ़िल्टर", "filters": "फ़िल्टर", "select": "चुनें", "selected": "चयनित", "choose": "चुनें", "pick": "चुनें", "apply": "लागू करें", "submit": "सबमिट करें", "submitted": "दर्ज हुआ", "send": "भेजें", "sent": "भेजा गया", "confirm": "पुष्टि करें", "confirmed": "पुष्ट", "cancel": "रद्द करें", "show": "दिखाएं", "hide": "छिपाएं", "view": "देखें", "see": "देखें", "check": "जांचें", "verify": "सत्यापित करें", "verified": "सत्यापित", "unverified": "असत्यापित", "upload": "अपलोड करें", "uploaded": "अपलोड हुआ", "attach": "जोड़ें", "attached": "संलग्न", "attachment": "संलग्नक", "attachments": "संलग्नक", "photo": "फोटो", "photos": "फोटो", "image": "छवि", "images": "छवियां", "file": "दर्ज करें", "click": "क्लिक करें", "tap": "टैप करें", "enter": "दर्ज करें", "type": "लिखें", "speak": "बोलें", "spoken": "बोला गया", "talk": "बात करें", "listen": "सुनें", "listening": "सुन रहा है", "record": "रिकॉर्ड", "recording": "रिकॉर्डिंग", "start": "शुरू करें", "stop": "रोकें", "again": "फिर से", "resume": "जारी रखें", "retry": "पुनः प्रयास करें", "export": "निर्यात", "download": "डाउनलोड", "copy": "कॉपी करें", "share": "साझा करें", "menu": "मेनू", "navigation": "नेविगेशन", "toggle": "टॉगल", "theme": "थीम", "themes": "थीम्स", "light": "लाइट", "dark": "डार्क", "language": "भाषा", "marathi": "मराठी", "hindi": "हिंदी", "hinglish": "हिंग्लिश", "minglish": "मिंग्लिश", "english": "अंग्रेजी", "senior": "वरिष्ठ नागरिक", "mode": "मोड", "text": "टेक्स्ट", "voice": "आवाज़", "audio": "ऑडियो", "microphone": "माइक्रोफ़ोन", "mic": "माइक", "transcript": "ट्रांसक्रिप्ट", "chat": "चैट", "message": "संदेश", "messages": "संदेश", "reply": "उत्तर", "question": "प्रश्न", "answer": "उत्तर", "details": "विवरण", "detail": "विवरण", "summary": "सारांश", "description": "विवरण", "notes": "टिप्पणियां", "note": "टिप्पणी", "reason": "कारण", "reasoning": "तर्क", "explain": "समझाएं", "explainability": "व्याख्या", "evidence": "प्रमाण", "proof": "प्रमाण", " precedents": "पिछले मामले", "precedents": "पिछले उदाहरण", "similar": "समान", "duplicate": "डुप्लिकेट", "duplicates": "डुप्लिकेट मामले", "cluster": "समूह", "clusters": "समूह", "group": "समूह", "groups": "समूह", "grouped": "समूहबद्ध", "incident": "घटना", "incidents": "घटनाएं", "hotspot": "हॉटस्पॉट", "heatmap": "हीटमैप", "radar": "रडार", "alert": "चेतावनी", "alerts": "चेतावनियां", "notification": "सूचना", "notifications": "सूचनाएं", "email": "ईमेल", "phone": "फ़ोन", "mobile": "मोबाइल", "number": "नंबर", "name": "नाम", "full": "पूरा", "user": "उपयोगकर्ता", "account": "खाता", "profile": "प्रोफ़ाइल", "password": "पासवर्ड", "login": "लॉगिन", "logout": "लॉगआउट", "sign": "साइन", "signed": "हस्ताक्षरित", "register": "पंजीकरण करें", "registration": "पंजीकरण", "auth": "प्रमाणीकरण", "secure": "सुरक्षित", "security": "सुरक्षा", "privacy": "गोपनीयता", "private": "निजी", "protected": "सुरक्षित", "protection": "संरक्षण", "confidential": "गोपनीय", "sensitive": "संवेदनशील", "identity": "पहचान", "hidden": "छिपा हुआ", "masked": "मास्क किया", "unmask": "पहचान देखें", "vault": "तिजोरी", "encrypted": "एन्क्रिप्टेड", "encryption": "एन्क्रिप्शन", "audit": "ऑडिट", "ledger": "खाता", "chain": "श्रृंखला", "hash": "हैश", "integrity": "अखंडता", "log": "लॉग", "logs": "लॉग", "trace": "ट्रेस", "traces": "ट्रेस रिकॉर्ड", "span": "अवधि", "spans": "अवधियाँ", "session": "सत्र", "citizen": "नागरिक", "citizens": "नागरिक", "officer": "अधिकारी", "officers": "अधिकारी", "supervisor": "पर्यवेक्षक", "admin": "प्रशासक", "liaison": "संपर्क अधिकारी", "worker": "कर्मचारी", "crew": "दल", "field": "फ़ील्ड", "team": "टीम", "staff": "स्टाफ", "employee": "कर्मचारी", "human": "मानव", "humans": "मनुष्य", "review": "समीक्षा", "reviewer": "समीक्षक", "portal": "पोर्टल", "command": "कमांड", "center": "केंद्र", "centre": "केंद्र", "dashboard": "डैशबोर्ड", "queue": "कतार", "triage": "वर्गीकरण", "analytics": "विश्लेषण", "directory": "निर्देशिका", "settings": "सेटिंग्स", "policy": "नीति", "rule": "नियम", "rules": "नियम", "gate": "द्वार", "master": "मास्टर", "deterministic": "निश्चित", "mandatory": "अनिवार्य", "strictly": "सख्ती से", "blocked": "जाम", "allowed": "अनुमत", "auto": "स्वतः", "automatic": "स्वचालित", "automated": "स्वचालित", "autonomous": "स्वायत्त", "agent": "एजेंट", "agents": "एजेंट", "agentic": "एजेंटिक", "assistant": "सहायक", "ai": "एआई", "model": "मॉडल", "pipeline": "पाइपलाइन", "confidence": "विश्वास", "sentiment": "भावना", "priority": "प्राथमिकता", "urgency": "तात्कालिकता", "severity": "गंभीरता", "status": "स्थिति", "stage": "चरण", "step": "कदम", "progress": "प्रगति", "history": "इतिहास", "timeline": "समयरेखा", "sla": "एसएलए", "deadline": "समयसीमा", "breach": "उल्लंघन", "overdue": "समयसीमा पार", "escalate": "उच्च अधिकारी को भेजें", "escalated": "आगे भेजा गया", "escalation": "एस्केलेशन", "grievance": "शिकायत", "grievances": "शिकायतें", "complaint": "शिकायत", "complaints": "शिकायतें", "ticket": "टिकट", "tickets": "टिकट", "case": "मामला", "cases": "मामले", "report": "रिपोर्ट", "reports": "रिपोर्ट", "problem": "समस्या", "problems": "समस्याएं", "issue": "समस्या", "issues": "समस्याएं", "draft": "ड्राफ्ट", "drafts": "ड्राफ्ट", "intake": "पंजीकरण", "category": "श्रेणी", "categories": "श्रेणियां", "subcategory": "उपश्रेणी", "department": "विभाग", "departments": "विभाग", "dept": "विभाग", "work": "कार्य", "order": "आदेश", "orders": "आदेश", "task": "कार्य", "tasks": "कार्य", "assign": "सौंपें", "assigned": "सौंपा गया", "assignee": "नियुक्त अधिकारी", "dispatch": "भेजें", "dispatched": "भेजा गया", "accepted": "स्वीकृत", "resolved": "समाधान हुआ", "resolution": "निस्तारण", "redressal": "निवारण", "complete": "पूर्ण", "completed": "पूर्ण हुआ", "completion": "पूर्णता", "repair": "मरम्मत", "dispute": "विवाद", "disputed": "विवादित", "reopen": "पुनः खोलें", "reopened": "पुनः खोला गया", "feedback": "प्रतिक्रिया", "rating": "रेटिंग", "satisfied": "संतुष्ट", "webhook": "वेबहुक", "webhooks": "वेबहुक्स", "sync": "सिंक", "synced": "सिंक हुआ", "stream": "स्ट्रीम", "api": "एपीआई", "public": "सार्वजनिक", "transparency": "पारदर्शिता", "district": "जिला", "city": "शहर", "town": "कस्बा", "rural": "ग्रामीण", "municipal": "नगरपालिका", "location": "स्थान", "locations": "स्थान", "locality": "इलाका", "area": "क्षेत्र", "ward": "वार्ड", "wards": "वार्ड", "landmark": "नज़दीकी स्थान", "taluka": "तालुका", "talukas": "तालुके", "map": "मानचित्र", "pin": "पिन", "pins": "पिन", "grid": "ग्रिड", "layer": "परत", "layers": "परतें", "tilt": "झुकाएं", "flat": "सपाट", "relief": "उभरा हुआ", "explode": "अलग करें", "join": "जोड़ें", "border": "सीमा", "borders": "सीमाएं", "boundary": "सीमा", "boundaries": "सीमाएं", "river": "नदी", "rivers": "नदियां", "highway": "राजमार्ग", "highways": "राजमार्ग", "rail": "रेल", "railway": "रेलवे", "road": "सड़क", "roads": "सड़कें", "water": "पानी", "supply": "आपूर्ति", "leak": "रिसाव", "leakage": "रिसाव", "drain": "नाली", "drainage": "जल निकासी", "waste": "कचरा", "garbage": "कूड़ा", "sanitation": "स्वच्छता", "toilet": "शौचालय", "electricity": "बिजली", "power": "बिजली", "wire": "तार", "streetlight": "स्ट्रीट लाइट", "pothole": "गड्ढा", "potholes": "गड्ढे", "damaged": "क्षतिग्रस्त", "broken": "टूटा", "exposed": "खुला", "dirty": "गंदा", "school": "स्कूल", "health": "स्वास्थ्य", "hospital": "अस्पताल", "clinic": "क्लिनिक", "ration": "राशन", "certificate": "प्रमाणपत्र", "pension": "पेंशन", "bus": "बस", "transport": "परिवहन", "agriculture": "कृषि", "flood": "बाढ़", "storm": "तूफान", "disaster": "आपदा", "police": "पुलिस", "safety": "सुरक्षा", "women": "महिला", "child": "बाल", "harassment": "उत्पीड़न", "revenue": "राजस्व", "education": "शिक्षा", "animal": "पशु", "food": "खाद्य", "social": "सामाजिक", "justice": "न्याय", "cell": "प्रकोष्ठ", "unit": "इकाई", "hub": "केंद्र", "zone": "क्षेत्र", "sector": "सेक्टर", "corridor": "कॉरिडोर", "north": "उत्तर", "south": "दक्षिण", "east": "पूर्व", "west": "पश्चिम", "central": "मध्य", "old": "पुराना", "market": "बाज़ार", "bazaar": "बाज़ार", "junction": "जंक्शन", "circle": "सर्कल", "belt": "क्षेत्र", "village": "गांव", "commercial": "व्यावसायिक", "residential": "आवासीय", "industrial": "औद्योगिक", "planned": "नियोजित", "civic": "नागरिक", "core": "मुख्य", "heritage": "विरासत", "colleges": "कॉलेज", "ring": "चक्र", "park": "पार्क", "garden": "बगीचा", "forest": "जंगल", "plateau": "पठार", "historic": "ऐतिहासिक", "fort": "किला", "upland": "ऊँचा क्षेत्र", "confluence": "संगम", "gateway": "प्रवेशद्वार", "transit": "परिवहन", "entry": "प्रवेश", "growth": "विकास", "hello": "नमस्ते", "welcome": "स्वागत है", "please": "कृपया", "thank": "धन्यवाद", "thanks": "धन्यवाद", "help": "सहायता", "support": "सहायता", "error": "त्रुटि", "failed": "विफल", "success": "सफल", "warning": "चेतावनी", "info": "जानकारी", "list": "सूची", "table": "तालिका", "page": "पृष्ठ", "button": "बटन", "form": "फ़ॉर्म", "forms": "फ़ॉर्म", "instant": "तुरंत", "fast": "तेज़", "smart": "स्मार्ट", "simple": "सरल", "easy": "आसान", "safe": "सुरक्षित", "free": "निःशुल्क", "optional": "वैकल्पिक", "required": "आवश्यक", "invalid": "अमान्य", "valid": "वैध", "found": "मिला", "missing": "गायब", "none": "कोई नहीं", "empty": "खाली", "matched": "मेल खाता", "matching": "मिलान", "detected": "पहचाना गया", "proposed": "प्रस्तावित", "connected": "जुड़ा हुआ", "offline": "ऑफ़लाइन", "online": "ऑनलाइन", "server": "सर्वर", "database": "डेटाबेस", "data": "डेटा", "personal": "व्यक्तिगत", "actor": "कर्ता", "action": "कार्रवाई", "actions": "कार्रवाइयां", "decision": "निर्णय", "decisions": "निर्णय", "outcome": "परिणाम", "result": "परिणाम", "results": "परिणाम", "percent": "प्रतिशत", "avg": "औसत", "average": "औसत", "compliance": "अनुपालन", "target": "लक्ष्य", "accountability": "जवाबदेही", "accountable": "जवाबदेह", "fair": "निष्पक्ष", "bias": "पक्षपात", "guest": "अतिथि", "continue": "जारी रखें", "create": "बनाएं", "manage": "प्रबंधन करें", "track": "ट्रैक करें", "tracking": "ट्रैकिंग", "tracker": "ट्रैकर", "inspect": "जांच करें", "monitor": "निगरानी करें", "watch": "देखें", "follow": "फ़ॉलो करें", "solve": "हल करें", "resolve": "हल करें", "filed": "दर्ज", "filing": "दाखिला", "separate": "अलग", "quick": "त्वरित", "global": "वैश्विक", "local": "स्थानीय", "official": "आधिकारिक", "authorized": "अधिकृत", "authorised": "अधिकृत", "timestamp": "समय", "date": "तिथि", "id": "आईडी", "code": "कोड", "key": "कुंजी", "token": "टोकन", "role": "भूमिका", "scope": "दायरा", "route": "भेजें", "routed": "भेजा गया", "routing": "रूटिंग", "redirect": "रीडायरेक्ट", "overview": "विवरण", "insights": "अंतर्दृष्टि", "metrics": "आँकड़े", "stats": "आँकड़े", "idle": "निष्क्रिय", "busy": "व्यस्त", "available": "उपलब्ध", "unavailable": "अनुपलब्ध", "enabled": "सक्रिय", "disabled": "बंद", "allow": "अनुमति दें", "block": "रोकें", "denied": "अस्वीकृत", "access": "पहुंच", "contact": "संपर्क", "address": "पता", "channel": "माध्यम", "whatsapp": "व्हाट्सएप", "sms": "एसएमएस", "probe": "जांच", "run": "चलाएं", "test": "परीक्षण", "preferences": "प्राथमिकताएं", "guide": "मार्गदर्शिका", "notice": "सूचना", "platform": "मंच", "system": "प्रणाली", "network": "नेटवर्क", "cloud": "क्लाउड", "web": "वेब", "site": "साइट", "need": "जरूरत", "needs": "चाहिए", "clearly": "स्पष्ट रूप से", "naturally": "स्वाभाविक रूप से", "directly": "सीधे", "automatically": "स्वतः", "instantly": "तुरंत", "go": "जाएं", "return": "लौटें", "exit": "बाहर", "left": "बाएं", "right": "दाएं", "up": "ऊपर", "down": "नीचे", "top": "शीर्ष", "bottom": "नीचे", "newnivaran": "न्यूनिवारण", "sahayak": "सहायक", "nanded": "नांदेड़", "ardhapur": "अर्धापुर", "mudkhed": "मुदखेड़", "bhokar": "भोकर", "biloli": "बिलोली", "degloor": "देगलूर", "kandhar": "कंधार", "loha": "लोहा", "naigaon": "नायगांव", "hadgaon": "हदगांव", "kinwat": "किनवट", "mahur": "माहूर", "dharmabad": "धर्माबाद", "umri": "उमरी", "himayatnagar": "हिमायतनगर", "mukhed": "मुखेड़", "hingoli": "हिंगोली", "yavatmal": "यवतमाल", "parbhani": "परभणी", "latur": "लातूर", "telangana": "तेलंगाना", "karnataka": "कर्नाटक", "godavari": "गोदावरी", "penganga": "पैनगंगा", "vazirabad": "वजीराबाद", "cidco": "सिडको", "taroda": "तरोडा", "itwara": "इतवारा", "shivaji": "शिवाजी", "nagar": "नगर", "anand": "आनंद", "bhagya": "भाग्य", "gokul": "गोकुल", "ganesh": "गणेश", "kautha": "कौठा", "waghala": "वाघाला", "asarjan": "असरजन", "vishnu": "विष्णु", "mondha": "मोंढा", "malegaon": "मालेगांव", "airport": "हवाई अड्डा", "maharashtra": "महाराष्ट्र", "gis": "जीआईएस", "langgraph": "लैंगग्राफ", "chains": "श्रृंखलाएं", "tamper": "छेड़छाड़", "evident": "रोधी", "tamper-evident": "छेड़छाड़-रोधी", "notify": "सूचित करें", "auto-notify": "स्वतः सूचना", "pre-breach": "उल्लंघन-पूर्व", "explorer": "खोजक", "sha-256": "एसएचए-256", "sha": "एसएचए", "pdf": "पीडीएफ", "ui": "यूआई", "url": "यूआरएल", "otp": "ओटीपी", "gps": "जीपीएस", "accept": "स्वीकार करें", "accessing": "पहुंच रहा है", "acquiring": "प्राप्त कर रहा है", "actors": "कर्ता", "add": "जोड़ें", "administration": "प्रशासन", "aes": "एईएस", "age": "उम्र", "agreement": "सहमति", "agricultural": "कृषि", "alongside": "साथ में", "already": "पहले से", "alt": "वैकल्पिक", "always": "हमेशा", "am": "हूँ", "analyze": "विश्लेषण करें", "android": "एंड्रॉइड", "animated": "चलायमान", "animation": "एनीमेशन", "another": "दूसरा", "anytime": "कभी भी", "apis": "एपीआई", "app": "ऐप", "appear": "दिखेगा", "appears": "दिखता है", "application": "आवेदन", "approve": "स्वीकृत करें", "archive": "अभिलेखागार", "arrow": "तीर", "ask": "पूछें", "asks": "पूछता है", "asr": "आवाज़ पहचान", "assessment": "मूल्यांकन", "asset": "संपत्ति", "assets": "संपत्तियां", "assignment": "नियुक्ति", "assisted": "सहायता प्राप्त", "audited": "ऑडिट किया गया", "aurora": "अरोरा", "authenticated": "प्रमाणित", "awaiting": "प्रतीक्षा में", "awakening": "जागरण", "badge": "बैज", "bar": "पट्टी", "bars": "पट्टियाँ", "benchmark": "मानदंड", "blind": "गोपनीय", "blocks": "रोकता है", "box": "बॉक्स", "brand": "ब्रांड", "broadcast": "प्रसारित करें", "built": "निर्मित", "calibration": "कैलिब्रेशन", "camera": "कैमरा", "canal": "नहर", "capture": "कैप्चर करें", "captured": "कैप्चर किया", "card": "कार्ड", "cards": "कार्ड", "cat": "श्रेणी", "cause": "कारण", "cells": "प्रकोष्ठ", "certificates": "प्रमाणपत्र", "chained": "श्रृंखलाबद्ध", "change": "बदलें", "character": "पात्र", "characters": "अक्षर", "charter": "चार्टर", "charters": "चार्टर", "checking": "जांच रहा है", "civil": "नागरिक", "classification": "वर्गीकरण", "classifier": "वर्गीकरण मॉडल", "cleaning": "सफाई", "cleanliness": "स्वच्छता", "closes": "बंद करता है", "closure": "समापन", "collection": "संग्रहण", "common": "सामान्य", "concern": "चिंता", "concerns": "चिंताएं", "concise": "संक्षिप्त", "concurrency": "समवर्ती क्षमता", "condition": "स्थिति", "configuration": "कॉन्फ़िगरेशन", "configure": "कॉन्फ़िगर करें", "configured": "निर्धारित", "confirmation": "पुष्टि", "confirming": "पुष्टि कर रहा है", "consolidate": "एकीकृत करें", "conversational": "संवादात्मक", "cookie": "कुकी", "coordinates": "निर्देशांक", "coordination": "समन्वय", "copied": "कॉपी हो गया", "corpus": "डेटा संग्रह", "correction": "सुधार", "could": "सका", "covered": "शामिल", "cross": "क्रॉस", "csv": "सीएसवी", "cuda": "जीपीयू", "customer": "नागरिक", "daily": "दैनिक", "damage": "क्षति", "dataset": "डेटा संग्रह", "daylight": "दिन का प्रकाश", "deadlines": "समय-सीमाएं", "decrypt": "डिक्रिप्ट करें", "delay": "देरी", "delayed": "विलंबित", "delivery": "डिलीवरी", "demo": "डेमो", "dense": "सघन", "describe": "वर्णन करें", "designed": "डिज़ाइन किया", "detect": "पहचानें", "detection": "पहचान", "detector": "डिटेक्टर", "development": "विकास", "device": "डिवाइस", "digit": "अंक", "digits": "अंक", "direct": "सीधा", "discovery": "खोज", "dispatches": "भेजता है", "dispatching": "भेज रहा है", "display": "दिखाएं", "disputing": "विवाद कर रहा है", "distribution": "वितरण", "does": "करता है", "domain": "डोमेन", "door": "दरवाज़ा", "drives": "चलाता है", "drops": "कमी", "due": "नियत", "dumping": "कचरा फेंकना", "dup": "डुप्लीकेट", "during": "दौरान", "duty": "ड्यूटी", "dynamic": "गतिशील", "earlier": "पहले", "economy": "बचत", "edge": "एज", "elderly": "बुजुर्ग", "electrical": "विद्युत", "eligible": "योग्य", "eligibility": "योग्यता", "else": "अन्य", "emerald": "पन्ना", "emergency": "आपातकालीन", "enable": "सक्षम करें", "encoding": "एन्कोडिंग", "end": "अंत", "endpoint": "एंडपॉइंट", "enforced": "लागू", "engine": "इंजन", "engineering": "अभियांत्रिकी", "enough": "पर्याप्त", "ensemble": "संयुक्त मॉडल", "entries": "प्रविष्टियाँ", "environment": "वातावरण", "estimated": "अनुमानित", "evaluation": "मूल्यांकन", "even": "भी", "event": "घटना", "evidence-only": "केवल-प्रमाण", "exact": "सटीक", "example": "उदाहरण", "examples": "उदाहरण", "expected": "अपेक्षित", "expose": "उजागर करें", "extension": "विस्तार", "external": "बाहरी", "facilities": "सुविधाएं", "facility": "सुविधा", "fallback": "वैकल्पिक", "families": "परिवार", "feature": "विशेषता", "features": "विशेषताएं", "feed": "फ़ीड", "final": "अंतिम", "fix": "ठीक करें", "fixed": "ठीक", "flag": "फ़्लैग", "flagged": "चिह्नित", "flags": "फ़्लैग्स", "flip": "पलटें", "flooding": "जलभराव", "focus": "ध्यान", "folders": "फ़ोल्डर", "font": "फ़ॉन्ट", "footpath": "फुटपाथ", "forever": "सदैव", "forward": "आगे", "fraud": "धोखाधड़ी", "fresh": "नया", "gap": "अंतर", "gaps": "कमियाँ", "gates": "द्वार", "gcm": "सुरक्षा कूट", "generated": "निर्मित", "genuine": "वास्तविक", "geo": "भू-स्थान", "geo-tag": "जियो-टैग", "geo-tagged": "जियो-टैग्ड", "geo-photo": "जियो-फोटो", "geo-proof": "जियो-प्रमाण", "get": "प्राप्त करें", "give": "दें", "glass": "कांच", "governing": "शासकीय", "government": "सरकारी", "gpu": "जीपीयू", "gram": "ग्राम", "guard": "रक्षक", "guarded": "सुरक्षित", "guards": "सुरक्षा करता है", "guided": "निर्देशित", "guidelines": "दिशानिर्देश", "hand": "हाथ", "handle": "संभालें", "handles": "संभालता है", "handoff": "हस्तांतरण", "handoffs": "हस्तांतरण", "hand-offs": "हस्तांतरण", "hazard": "खतरा", "hazards": "खतरे", "head": "मुख्य", "header": "शीर्ष भाग", "headers": "शीर्षक", "healthcheck": "स्वास्थ्य जांच", "held": "रोका गया", "helps": "मदद करता है", "hiding": "छिपाना", "historical": "ऐतिहासिक", "hmac": "सुरक्षा कूट", "hold": "रोक", "holdout": "परीक्षण", "holistic": "समग्र", "horizontal": "क्षैतिज", "host": "होस्ट", "hover": "होवर", "husbandry": "पशुपालन", "hybrid": "संयुक्त", "icon": "आइकन", "icons": "आइकन", "identity-hiding": "पहचान-छिपी", "immediate": "तत्काल", "immediately": "तुरंत", "impact": "प्रभाव", "improvement": "सुधार", "includes": "शामिल है", "inclusion": "समावेशन", "indexed": "सूचीबद्ध", "indexing": "सूचीकरण", "indic": "भारतीय भाषा", "indigo": "नीला", "individual": "व्यक्तिगत", "inference": "अनुमान", "infrastructure": "बुनियादी ढांचा", "initial": "प्रारंभिक", "initialize": "प्रारंभ करें", "injection": "इंजेक्शन", "input": "इनपुट", "inside": "अंदर", "inspection": "निरीक्षण", "inspector": "निरीक्षक", "instruction": "निर्देश", "instructions": "निर्देश", "integrated": "एकीकृत", "intent": "उद्देश्य", "intents": "उद्देश्य", "interactive": "इंटरैक्टिव", "intro": "परिचय", "irregular": "अनियमित", "irrigation": "सिंचाई", "isolation": "पृथक्करण", "it": "यह", "items": "मदें", "jago": "जागो", "joined": "जुड़ा हुआ", "judge": "निर्णायक", "jurisdiction": "अधिकार क्षेत्र", "just": "बस", "justification": "औचित्य", "keeping": "रख रहा है", "keyed": "कूटबद्ध", "keyword": "मुख्य शब्द", "kinematics": "गति विज्ञान", "known": "ज्ञात", "label": "लेबल", "land": "भूमि", "lang": "भाषा", "langfuse": "लैंगफ्यूज़", "langsmith": "लैंगस्मिथ", "languages": "भाषाएं", "large": "बड़ा", "larger": "और बड़ा", "launch": "शुरू करें", "layout": "लेआउट", "leaking": "रिस रहा है", "learned": "सीखा हुआ", "legal": "कानूनी", "level": "स्तर", "lighting": "रोशनी", "likely": "संभावित", "limit": "सीमा", "link": "लिंक", "linked": "जुड़ा हुआ", "litter": "कूड़ा", "livestock": "पशुधन", "load": "लोड करें", "loaded": "लोड हो गया", "localised": "स्थानीय", "localized": "स्थानीय", "located": "स्थित", "locked": "लॉक", "logged": "दर्ज", "logo": "प्रतीक चिह्न", "look": "देखें", "lookup": "खोज", "loop": "चक्र", "lower": "निचला", "macro": "समग्र", "made": "बनाया", "magnifier": "आवर्धक लेंस", "magnifying": "आवर्धक", "main": "मुख्य", "maintenance": "रखरखाव", "make": "बनाएं", "management": "प्रबंधन", "mapping": "मानचित्रण", "mark": "चिह्नित करें", "masking": "पहचान छिपाना", "masks": "छिपाता है", "match": "मेल", "matches": "मेल खाता है", "matrix": "मैट्रिक्स", "max": "अधिकतम", "may": "सकता है", "mean": "औसत", "measure": "माप", "mechanism": "तंत्र", "medical": "चिकित्सा", "meet": "मिलें", "member": "सदस्य", "members": "सदस्यगण", "memory": "स्मृति", "mesh": "जाल", "meta": "मेटा", "method": "तरीका", "metric": "मापदंड", "midnight": "अर्धरात्रि", "millions": "लाखों", "min": "न्यूनतम", "missed": "छूटा हुआ", "ml": "मशीन लर्निंग", "mock": "नकली/डेमो", "models": "मॉडल", "motion": "गति", "multi": "बहु", "multi-output": "बहु-आउटपुट", "nagrik": "नागरिक", "nameplate": "नामपट्टिका", "nav": "नेविगेशन", "nearby": "नज़दीकी", "needed": "आवश्यक", "never": "कभी नहीं", "newly": "नव", "niva": "निवा", "nodal": "नोडल", "non": "गैर", "non-operational": "गैर-कार्यशील", "normal": "सामान्य", "notifies": "सूचित करता है", "numbers": "संख्याएं", "observability": "निरीक्षण क्षमता", "once": "एक बार", "opening": "खुल रहा है", "opens": "खुलता है", "operational": "कार्यशील", "option": "विकल्प", "options": "विकल्प", "out": "बाहर", "outbox": "आउटबॉक्स", "output": "परिणाम", "outputs": "परिणाम", "overlap": "अतिव्यापन", "owner": "स्वामी", "pack": "समूह", "pair": "जोड़ी", "panchayat": "पंचायत", "panel": "पैनल", "partial": "आंशिक", "partially": "आंशिक रूप से", "past": "पिछला", "pause": "रोकें", "paused": "रुका हुआ", "peak": "शिखर", "permanently": "स्थायी रूप से", "phrase": "वाक्यांश", "pii": "व्यक्तिगत जानकारी", "pinned": "पिन किया", "placeholder": "प्लेसहोल्डर", "plaque": "पट्टिका", "play": "चलाएं", "policy-gate": "नीति-द्वार", "poor": "खराब", "portrait": "चित्र", "positive": "सकारात्मक", "possible": "संभावित", "pre": "पूर्व", "pre-selected": "पहले से चयनित", "precedent": "पिछला उदाहरण", "predictions": "भविष्यवाणियां", "predictive": "भविष्यसूचक", "predictor": "पूर्वानुमान मॉडल", "preferred": "पसंदीदा", "preserved": "संरक्षित", "preserving": "संरक्षित रखते हुए", "pressure": "दबाव", "preview": "पूर्वावलोकन", "primary": "प्राथमिक", "prior": "पूर्व", "priorities": "प्राथमिकताएं", "prioritized": "प्राथमिकता प्राप्त", "proactive": "सक्रिय", "process": "प्रक्रिया", "processing": "प्रक्रिया चल रही है", "prompt": "प्रॉम्प्ट", "protect": "सुरक्षित करें", "provided": "प्रदान किया", "provider": "प्रदाता", "pulse": "स्पंदन", "quality": "गुणवत्ता", "queues": "कतारें", "rag": "संदर्भ प्रणाली", "raised": "उठाया गया", "rated": "रेट किया", "raw": "कच्चा", "rbac": "भूमिका नियंत्रण", "read": "पढ़ें", "real-time": "रियल-टाइम", "received": "प्राप्त हुआ", "recent": "हाल का", "recommend": "सुझाव दें", "recommended": "अनुशंसित", "recorded": "दर्ज", "records": "रिकॉर्ड", "redacted": "हटाया गया", "redirected": "रीडायरेक्ट किया", "reduce": "कम करें", "reference": "संदर्भ", "referrals": "संदर्भ", "region": "क्षेत्र", "regular": "नियमित", "regularized": "नियमित", "reject": "अस्वीकार", "rejected": "अस्वीकृत", "related": "संबंधित", "relevant": "प्रासंगिक", "reliability": "विश्वसनीयता", "remaining": "शेष", "remains": "रहता है", "remote": "दूरस्थ", "reopening": "पुनः खोल रहा है", "reopens": "पुनः खोलता है", "repeated": "दोहराया गया", "replay": "फिर चलाएं", "reported": "दर्ज", "reporter": "शिकायतकर्ता", "request": "अनुरोध", "requiring": "आवश्यकता वाला", "responsible": "जिम्मेदार", "rest": "शेष", "restoring": "बहाल कर रहा है", "retained": "बनाए रखा", "retake": "फिर से लें", "retrieved": "प्राप्त किया", "revalidate": "पुनः सत्यापित करें", "rich": "समृद्ध", "risks": "जोखिम", "root": "मूल", "routine": "नियमित", "router": "राउटर", "row": "पंक्ति", "rows": "पंक्तियाँ", "saffron": "केसरिया", "sample": "नमूना", "sanitizer": "सैनिटाइज़र", "scale": "पैमाना", "scam": "धोखाधड़ी", "scan": "स्कैन", "scanning": "स्कैन कर रहा है", "scenario": "परिदृश्य", "scheme": "योजना", "schemes": "योजनाएं", "scoped": "सीमित", "scores": "स्कोर", "script": "लिपि", "scroll": "स्क्रॉल", "searchable": "खोजने योग्य", "securely": "सुरक्षित रूप से", "seed": "प्रारंभिक डेटा", "segment": "खंड", "selector": "चयनकर्ता", "semantics": "अर्थ", "sensitivity": "संवेदनशीलता", "service": "सेवा", "services": "सेवाएं", "shader": "शेडर", "shift": "बदलें", "shop": "दुकान", "short": "संक्षिप्त", "sidebar": "साइडबार", "sidewalk": "फुटपाथ", "silent": "मूक", "similarity": "समानता", "simultaneously": "एक साथ", "single": "एकल", "size": "आकार", "slash": "स्लैश", "smooth": "सुगम", "smoothly": "आसानी से", "so": "इसलिए", "source": "स्रोत", "space": "स्थान", "spaces": "स्थान", "spam": "स्पैम", "speaking": "बोल रहा है", "speech": "भाषण", "speed": "गति", "ssrf": "सुरक्षा संरक्षण", "stale": "पुराना", "stamped": "अंकित", "star": "सितारा", "stars": "सितारे", "startup": "शुरुआत", "state": "स्थिति", "states": "स्थितियाँ", "sticker": "स्टिकर", "still": "अभी भी", "stops": "स्टॉप", "store": "भंडार", "stray": "आवारा", "street": "सड़क", "streetlights": "स्ट्रीट लाइट", "strict": "सख्त", "string": "टेक्स्ट", "strip": "पट्टी", "structural": "संरचनात्मक", "structured": "संरचित", "structures": "संरचनाएं", "studio": "स्टूडियो", "submission": "पंजीकरण", "submissions": "पंजीकरण", "sunrise": "सूर्योदय", "supervisors": "पर्यवेक्षक", "supplies": "आपूर्ति", "supporting": "सहायक", "switch": "बदलें", "switcher": "चयनकर्ता", "synthetic": "कृत्रिम/नमुना", "tab": "टैब", "tagline": "नारा", "tagged": "टैग किया", "tech": "तकनीक", "threat": "धमकी", "thresholds": "सीमाएं", "title": "शीर्षक", "tool": "टूल", "tools": "उपकरण", "trained": "प्रशिक्षित", "training": "प्रशिक्षण", "trigger": "ट्रिगर", "triggers": "ट्रिगर करता है", "trust": "विश्वास", "truth": "सत्य", "two-wheeler": "दोपहिया", "unable": "असमर्थ", "unauthorized": "अनधिकृत", "unauthorised": "अनधिकृत", "understand": "समझें", "unified": "एकीकृत", "unmasked": "पहचान उजागर", "unresolved": "अनसुलझा", "unsafe": "असुरक्षित", "unsatisfied": "असंतुष्ट", "upper": "ऊपरी", "urban": "शहरी", "use": "उपयोग करें", "users": "उपयोगकर्ता", "using": "उपयोग करके", "vaults": "तिजोरियाँ", "verdict": "निर्णय", "verification": "सत्यापन", "veterinary": "पशु चिकित्सा", "video": "वीडियो", "videocam": "वीडियो कैमरा", "videos": "वीडियो", "vigilance": "सतर्कता", "visible": "दिखाई देने योग्य", "visual": "दृश्य", "volume": "ध्वनि", "warnings": "चेतावनियां", "way": "तरीका", "webgl": "वेबजीएल", "website": "वेबसाइट", "welfare": "कल्याण", "while": "जबकि", "whisper": "आवाज़ पहचान", "wide": "चौड़ा", "women-safety": "महिला-सुरक्षा", "workbench": "कार्यक्षेत्र", "workers": "कर्मचारी", "working": "कार्यरत", "works": "कार्य करता है", "workspace": "कार्यक्षेत्र", "wrong": "गलत", "xss": "सुरक्षा संरक्षण", "near": "पास", "residents": "निवासी", "scheduled": "निर्धारित", "visit": "दौरा", "around": "लगभग", "advisory": "सलाह", "requires": "आवश्यक है", "roof": "छत", "did": "किया", "point": "स्थान", "path": "मार्ग", "seating": "बैठने की जगह", "roadside": "सड़क किनारे", "information": "जानकारी", "there": "वहाँ", "supplied": "आपूर्ति किया गया", "unusual": "असामान्य", "section": "खंड", "several": "कई", "take": "लें", "place": "स्थान", "arrange": "व्यवस्था करें", "workflow": "कार्यप्रवाह", "restricted": "प्रतिबंधित", "walking": "पैदल चलना", "uneven": "असमान", "referral": "संदर्भ", "referred": "भेजा गया", "overflowing": "उफनता हुआ", "rainfall": "वर्षा", "minor": "मामूली", "classroom": "कक्षा", "morning": "सुबह", "lane": "गली", "benefit": "लाभ", "washroom": "शौचालय", "functioning": "कार्यरत", "properly": "ठीक से", "pipe": "पाइप", "flowing": "बहता हुआ", "onto": "पर", "difficult": "कठिन", "pedestrians": "पैदल यात्री", "schedule": "समय-सारणी", "beyond": "परे", "period": "अवधि", "rain": "बारिश", "being": "हो रहा है", "cleaned": "साफ़ किया गया", "plot": "भूखंड", "drinking": "पीने का", "household": "घरेलू", "collected": "एकत्रित", "beneficiary": "लाभार्थी", "community": "समुदाय", "few": "कुछ", "continuously": "लगातार", "colour": "रंग", "residence": "निवास", "tiles": "टाइलें", "loose": "ढीला", "receiving": "प्राप्त हो रहा है", "indicated": "दर्शाया गया", "belongs": "संबंधित है", "developed": "विकसित", "wheelers": "दुपहिया/चौपहिया", "swerving": "मुड़ना", "me": "मुझे", "through": "के माध्यम से", "farmers": "किसान", "functional": "क्रियाशील", "waiting": "प्रतीक्षा", "fan": "पंखा", "shelter": "आश्रय", "stagnating": "रुका हुआ", "nights": "रातें", "reaching": "पहुँच रहा है", "accumulating": "जमा हो रहा है", "dumped": "डाला गया", "cable": "केबल", "hanging": "लटकता हुआ", "smell": "दुर्गंध", "recurred": "फिर से हुआ", "heavy": "भारी", "waterlogging": "जलभराव", "vehicle": "वाहन", "surface": "सतह", "approach": "संपर्क मार्ग", "contain": "शामिल", "incorrect": "गलत", "board": "सूचना पट्ट", "response": "प्रतिक्रिया", "guidance": "मार्गदर्शन", "correcting": "सुधार", "associated": "संबद्ध", "backend": "बैकएंड", "desk": "डेस्क", "office": "कार्यालय", "wai": "वाई", "islapur": "इस्लापुर", "pimparkhed": "पिंपरखेड", "thara": "थारा", "mughat": "मुघाट", "takli": "टाकली", "kuntur": "कुंतुर", "lahan": "लाहान", "narsi": "नरसी", "gunj": "गुंज", "dhanora": "धानोरा", "sonkhed": "सोनखेड", "malgund": "मालगुंड", "kinhi": "किन्ही", "jamb": "जांब", "ravi": "रावी", "bahadarpura": "बहादुरपुरा", "pathrad": "पाथराड", "tamsa": "तामसा", "pangri": "पांगरी", "babulgaon": "बाबुलगांव", "karkheli": "करखेली", "hanegaon": "हनेगांव", "barad": "बारड", "shirur": "शिरूर", "rui": "रुई", "sindhi": "सिंधी", "pota": "पोटा", "wazirabad": "वजीराबाद", "anjankhed": "अंजनखेड", "administrative": "प्रशासनिक", "apmc": "कृषि मंडी समिति", "arterial": "मुख्य मार्ग", "bank": "तट", "devi": "देवी", "feeder": "फीडर", "housing": "आवास", "hq": "मुख्यालय", "khairgaon": "खैरगांव", "mid": "मध्य", "outer": "बाहरी", "renuka": "रेणुका", "riverbank": "नदी तट", "rotate": "घुमाएँ", "sh": "राज्य मार्ग", "southern": "दक्षिणी", "southernmost": "दक्षिणतम", "trade": "व्यापार", "approx": "लगभग", "browser": "ब्राउज़र", "permission": "अनुमति", "picker": "चयनकर्ता", "rec": "रिकॉर्डिंग", "secs": "सेकंड", "stamp": "मुहर", "reviewable": "समीक्षा योग्य", "explanation": "व्याख्या", "ids": "आईडी", "conf": "विश्वास", "patched": "सुधारा गया", "too": "भी", "window": "विंडो", "en": "अंग्रेज़ी", "true": "हाँ", "false": "नहीं", "i": "मैं", "resend": "पुनः भेजें", "indian": "भारतीय", "random": "यादृच्छिक", "expand": "बड़ा करें", "fullscreen": "पूर्ण स्क्रीन", "shrink": "छोटा करें", "expires": "समाप्त होता है", "v3": "संस्करण ३", "jpg": "जेपीजी", "png": "पीएनजी", "webp": "वेबपी", "intervention": "हस्तक्षेप", "authentication": "प्रमाणीकरण", "mobile otp authentication": "मोबाइल ओटीपी प्रमाणीकरण", "aloud": "ज़ोर से", "architecture": "संरचना", "balanced": "संतुलित", "cosine": "कोसाइन", "hardware": "हार्डवेयर", "retrieval": "पुनर्प्राप्ति", "structuring": "संरचना निर्माण", "synthesis": "संश्लेषण", "vector": "सदिश", "submitting": "सबमिट कर रहा है", "retains": "बनाए रखता है", "leading": "प्रमुख"},
    hg: {"a": "ek", "an": "ek", "the": "", "and": "aur", "or": "ya", "of": "ka", "in": "mein", "to": "ko", "for": "ke liye", "from": "se", "on": "par", "at": "par", "by": "dwara", "with": "ke sath", "without": "bina", "is": "hai", "are": "hain", "was": "tha", "were": "the", "be": "ho", "not": "nahi", "no": "nahi", "all": "sabhi", "any": "koi bhi", "more": "aur", "new": "naya", "your": "aapka", "you": "aap", "our": "hamara", "my": "mera", "this": "yeh", "that": "woh", "here": "yahan", "now": "abhi", "only": "sirf", "yet": "abhi tak", "will": "hoga", "can": "sakte", "must": "zaroori", "how": "kaise", "what": "kya", "why": "kyon", "when": "kab", "where": "kahan", "if": "agar", "as": "jaise", "its": "iska", "has": "hai", "have": "hain", "been": "hua", "into": "mein", "after": "ke baad", "before": "pehle", "about": "ke bare mein", "also": "bhi", "under": "ke neeche", "across": "bhar mein", "until": "tak", "every": "har", "each": "har", "one": "ek", "two": "do", "three": "teen", "four": "char", "five": "panch", "six": "chhe", "zero": "zero", "per": "prati", "via": "dwara", "yes": "haan", "off": "band", "back": "wapas", "home": "home", "open": "khula", "close": "band", "closed": "band", "next": "agla", "previous": "pichhla", "first": "pehla", "last": "aakhri", "above": "upar", "below": "neeche", "both": "dono", "other": "doosra", "same": "same", "such": "aise", "real": "asli", "time": "samay", "day": "din", "days": "din", "hour": "ghanta", "hours": "ghante", "minute": "minute", "minutes": "minute", "today": "aaj", "week": "hafta", "month": "mahina", "year": "saal", "live": "live", "current": "abhi ka", "latest": "taza", "total": "kul", "count": "ginti", "score": "score", "rate": "rate karein", "risk": "risk", "high": "high", "medium": "medium", "low": "kam", "critical": "bahut gambhir", "urgent": "zaroori", "pending": "pending", "active": "active", "inactive": "band", "ready": "taiyar", "loading": "load ho raha hai", "saving": "save ho raha hai", "saved": "save kiya", "save": "save karein", "edit": "edit", "editable": "edit kar sakte", "update": "update karein", "updated": "update hua", "updates": "updates", "delete": "delete", "remove": "hatayein", "clear": "clear", "reset": "reset karein", "refresh": "refresh karein", "search": "khojein", "filter": "filter", "filters": "filters", "select": "chunein", "selected": "chuna hua", "choose": "chunein", "pick": "chunein", "apply": "lagu karein", "submit": "submit karein", "submitted": "submit hua", "send": "bhejein", "sent": "bheja gaya", "confirm": "confirm", "confirmed": "confirm hua", "cancel": "cancel karein", "show": "dikhayein", "hide": "chhupayein", "view": "dekhein", "see": "dekhein", "check": "check karein", "verify": "verify karein", "verified": "verified", "unverified": "unverified", "upload": "upload karein", "uploaded": "upload hua", "attach": "jodein", "attached": "juda hua", "attachment": "file", "attachments": "files", "photo": "photo", "photos": "photos", "image": "photo", "images": "photos", "file": "file karein", "click": "click karein", "tap": "tap karein", "enter": "daalein", "type": "likhein", "speak": "bolein", "spoken": "bola gaya", "talk": "baat karein", "listen": "sunein", "listening": "sun raha hai", "record": "record karein", "recording": "recording", "start": "shuru karein", "stop": "rokein", "again": "phir se", "resume": "jaari rakhein", "retry": "dobara try karein", "export": "export", "download": "download", "copy": "copy karein", "share": "share karein", "menu": "menu", "navigation": "navigation", "toggle": "toggle", "theme": "theme", "themes": "themes", "light": "light", "dark": "dark", "language": "bhasha", "marathi": "Marathi", "hindi": "Hindi", "hinglish": "Hinglish", "minglish": "Minglish", "english": "English", "senior": "bada text", "mode": "mode", "text": "text", "voice": "awaaz", "audio": "audio", "microphone": "mic", "mic": "mic", "transcript": "transcript", "chat": "chat", "message": "message", "messages": "messages", "reply": "jawab", "question": "sawal", "answer": "jawab", "details": "details", "detail": "detail", "summary": "summary", "description": "detail", "notes": "notes", "note": "note", "reason": "wajah", "reasoning": "tark", "explain": "samjhayein", "explainability": "explainability", "evidence": "saboot", "proof": "proof", " precedents": "pichhle cases", "precedents": "pichhle cases", "similar": "milta julta", "duplicate": "duplicate", "duplicates": "duplicates", "cluster": "group", "clusters": "groups", "group": "group", "groups": "groups", "grouped": "group kiya", "incident": "ghatna", "incidents": "ghatnayein", "hotspot": "hotspot", "heatmap": "heatmap", "radar": "radar", "alert": "alert", "alerts": "alerts", "notification": "alert", "notifications": "alerts", "email": "email", "phone": "phone", "mobile": "mobile", "number": "number", "name": "naam", "full": "poora", "user": "user", "account": "account", "profile": "profile", "password": "password", "login": "login", "logout": "logout", "sign": "sign", "signed": "sign hua", "register": "register karein", "registration": "registration", "auth": "auth", "secure": "safe", "security": "suraksha", "privacy": "privacy", "private": "private", "protected": "protected", "protection": "suraksha", "confidential": "confidential", "sensitive": "sensitive", "identity": "pehchan", "hidden": "chhupa", "masked": "masked", "unmask": "unmask karein", "vault": "vault", "encrypted": "encrypted", "encryption": "encryption", "audit": "audit", "ledger": "ledger", "chain": "chain", "hash": "hash", "integrity": "integrity", "log": "log", "logs": "logs", "trace": "trace", "traces": "traces", "span": "span", "spans": "spans", "session": "session", "citizen": "nagrik", "citizens": "nagrik", "officer": "officer", "officers": "officers", "supervisor": "supervisor", "admin": "admin", "liaison": "liaison", "worker": "worker", "crew": "crew", "field": "field", "team": "team", "staff": "staff", "employee": "employee", "human": "human", "humans": "insaan", "review": "review", "reviewer": "reviewer", "portal": "portal", "command": "command", "center": "kendra", "centre": "kendra", "dashboard": "dashboard", "queue": "queue", "triage": "triage", "analytics": "analytics", "directory": "directory", "settings": "settings", "policy": "policy", "rule": "niyam", "rules": "niyam", "gate": "gate", "master": "master", "deterministic": "fixed", "mandatory": "zaroori", "strictly": "sakhti se", "blocked": "jam", "allowed": "allowed", "auto": "auto", "automatic": "auto", "automated": "auto", "autonomous": "autonomous", "agent": "agent", "agents": "agents", "agentic": "agentic", "assistant": "sahayak", "ai": "AI", "model": "model", "pipeline": "pipeline", "confidence": "confidence", "sentiment": "bhavna", "priority": "prathmikta", "urgency": "urgency", "severity": "gambhirta", "status": "status", "stage": "stage", "step": "step", "progress": "progress", "history": "history", "timeline": "timeline", "sla": "SLA", "deadline": "deadline", "breach": "breach", "overdue": "late", "escalate": "escalate karein", "escalated": "escalate hua", "escalation": "escalation", "grievance": "shikayat", "grievances": "shikayatein", "complaint": "shikayat", "complaints": "shikayatein", "ticket": "ticket", "tickets": "tickets", "case": "case", "cases": "cases", "report": "report", "reports": "reports", "problem": "problem", "problems": "problems", "issue": "issue", "issues": "issues", "draft": "draft", "drafts": "drafts", "intake": "intake", "category": "category", "categories": "categories", "subcategory": "subcategory", "department": "vibhag", "departments": "vibhag", "dept": "vibhag", "work": "kaam", "order": "order", "orders": "orders", "task": "kaam", "tasks": "kaam", "assign": "assign karein", "assigned": "assign hua", "assignee": "assignee", "dispatch": "dispatch karein", "dispatched": "dispatch hua", "accepted": "accept hua", "resolved": "solve hua", "resolution": "samadhan", "redressal": "nivaran", "complete": "complete", "completed": "complete hua", "completion": "complete", "repair": "repair", "dispute": "dispute", "disputed": "disputed", "reopen": "reopen karein", "reopened": "reopen hua", "feedback": "feedback", "rating": "rating", "satisfied": "santusht", "webhook": "webhook", "webhooks": "webhooks", "sync": "sync", "synced": "sync hua", "stream": "stream", "api": "API", "public": "public", "transparency": "transparency", "district": "jilha", "city": "shahar", "town": "town", "rural": "gramin", "municipal": "municipal", "location": "jagah", "locations": "jagah", "locality": "ilaka", "area": "area", "ward": "ward", "wards": "wards", "landmark": "landmark", "taluka": "taluka", "talukas": "talukas", "map": "map", "pin": "pin", "pins": "pins", "grid": "grid", "layer": "layer", "layers": "layers", "tilt": "tilt", "flat": "flat", "relief": "relief", "explode": "alag karein", "join": "jodein", "border": "seema", "borders": "seemayein", "boundary": "seema", "boundaries": "seemayein", "river": "nadi", "rivers": "nadiyan", "highway": "highway", "highways": "highways", "rail": "rail", "railway": "railway", "road": "sadak", "roads": "sadkein", "water": "paani", "supply": "supply", "leak": "leak", "leakage": "leakage", "drain": "nali", "drainage": "drainage", "waste": "kachra", "garbage": "kachra", "sanitation": "swachhata", "toilet": "toilet", "electricity": "bijli", "power": "bijli", "wire": "taar", "streetlight": "street light", "pothole": "khadda", "potholes": "khadde", "damaged": "kharab", "broken": "toota", "exposed": "khula", "dirty": "ganda", "school": "school", "health": "arogya", "hospital": "hospital", "clinic": "clinic", "ration": "rashan", "certificate": "certificate", "pension": "pension", "bus": "bus", "transport": "transport", "agriculture": "kheti", "flood": "baadh", "storm": "toofan", "disaster": "aapda", "police": "police", "safety": "suraksha", "women": "mahila", "child": "bachcha", "harassment": "harassment", "revenue": "revenue", "education": "shiksha", "animal": "pashu", "food": "food", "social": "samajik", "justice": "nyay", "cell": "kaksh", "unit": "unit", "hub": "hub", "zone": "zone", "sector": "sector", "corridor": "corridor", "north": "uttar", "south": "dakshin", "east": "purva", "west": "pashchim", "central": "madhya", "old": "purana", "market": "bazaar", "bazaar": "bazaar", "junction": "junction", "circle": "circle", "belt": "belt", "village": "gaon", "commercial": "commercial", "residential": "residential", "industrial": "industrial", "planned": "planned", "civic": "nagari", "core": "core", "heritage": "heritage", "colleges": "colleges", "ring": "ring", "park": "park", "garden": "garden", "forest": "jungle", "plateau": "pathar", "historic": "aitihasik", "fort": "qila", "upland": "upland", "confluence": "sangam", "gateway": "gateway", "transit": "transit", "entry": "entry", "growth": "vikas", "hello": "namaste", "welcome": "swagat", "please": "please", "thank": "dhanyavaad", "thanks": "thanks", "help": "madad", "support": "support", "error": "error", "failed": "fail hua", "success": "safal", "warning": "warning", "info": "jankari", "list": "list", "table": "table", "page": "page", "button": "button", "form": "form", "forms": "forms", "instant": "turant", "fast": "fast", "smart": "smart", "simple": "aasan", "easy": "aasan", "safe": "safe", "free": "free", "optional": "optional", "required": "zaroori", "invalid": "galat", "valid": "sahi", "found": "mila", "missing": "missing", "none": "koi nahi", "empty": "khali", "matched": "match hua", "matching": "matching", "detected": "detect hua", "proposed": "sujhav", "connected": "connected", "offline": "offline", "online": "online", "server": "server", "database": "database", "data": "data", "personal": "personal", "actor": "actor", "action": "action", "actions": "actions", "decision": "faisla", "decisions": "faisle", "outcome": "result", "result": "result", "results": "results", "percent": "percent", "avg": "ausat", "average": "ausat", "compliance": "compliance", "target": "target", "accountability": "jawabdehi", "accountable": "jawabdeh", "fair": "fair", "bias": "bias", "guest": "guest", "continue": "aage badhein", "create": "banayein", "manage": "manage karein", "track": "track karein", "tracking": "tracking", "tracker": "tracker", "inspect": "check karein", "monitor": "monitor karein", "watch": "dekhein", "follow": "follow karein", "solve": "solve karein", "resolve": "solve karein", "filed": "file hua", "filing": "filing", "separate": "alag", "quick": "jaldi", "global": "global", "local": "local", "official": "official", "authorized": "authorized", "authorised": "authorised", "timestamp": "samay", "date": "tarikh", "id": "ID", "code": "code", "key": "key", "token": "token", "role": "role", "scope": "scope", "route": "route", "routed": "route hua", "routing": "routing", "redirect": "redirect", "overview": "overview", "insights": "insights", "metrics": "metrics", "stats": "stats", "idle": "idle", "busy": "busy", "available": "available", "unavailable": "unavailable", "enabled": "on", "disabled": "off", "allow": "allow karein", "block": "rokein", "denied": "mana", "access": "access", "contact": "sampark", "address": "pata", "channel": "channel", "whatsapp": "WhatsApp", "sms": "SMS", "probe": "check", "run": "chalayein", "test": "test", "preferences": "preferences", "guide": "guide", "notice": "notice", "platform": "platform", "system": "system", "network": "network", "cloud": "cloud", "web": "web", "site": "site", "need": "zaroorat", "needs": "chahiye", "clearly": "saaf", "naturally": "sahaj", "directly": "seedhe", "automatically": "apne aap", "instantly": "turant", "go": "jayein", "return": "wapas jayein", "exit": "bahar", "left": "bayein", "right": "dayein", "up": "upar", "down": "neeche", "top": "upar", "bottom": "neeche", "newnivaran": "NewNivaran", "sahayak": "Sahayak", "nanded": "Nanded", "ardhapur": "Ardhapur", "mudkhed": "Mudkhed", "bhokar": "Bhokar", "biloli": "Biloli", "degloor": "Degloor", "kandhar": "Kandhar", "loha": "Loha", "naigaon": "Naigaon", "hadgaon": "Hadgaon", "kinwat": "Kinwat", "mahur": "Mahur", "dharmabad": "Dharmabad", "umri": "Umri", "himayatnagar": "Himayatnagar", "mukhed": "Mukhed", "hingoli": "Hingoli", "yavatmal": "Yavatmal", "parbhani": "Parbhani", "latur": "Latur", "telangana": "Telangana", "karnataka": "Karnataka", "godavari": "Godavari", "penganga": "Penganga", "vazirabad": "Vazirabad", "cidco": "CIDCO", "taroda": "Taroda", "itwara": "Itwara", "shivaji": "Shivaji", "nagar": "Nagar", "anand": "Anand", "bhagya": "Bhagya", "gokul": "Gokul", "ganesh": "Ganesh", "kautha": "Kautha", "waghala": "Waghala", "asarjan": "Asarjan", "vishnu": "Vishnu", "mondha": "Mondha", "malegaon": "Malegaon", "airport": "Airport", "maharashtra": "Maharashtra", "gis": "GIS", "langgraph": "LangGraph", "chains": "chains", "tamper": "tamper", "evident": "evident", "tamper-evident": "tamper-evident", "notify": "notify karein", "auto-notify": "auto-notify", "pre-breach": "pre-breach", "explorer": "explorer", "sha-256": "SHA-256", "sha": "SHA", "pdf": "PDF", "ui": "UI", "url": "URL", "otp": "OTP", "gps": "GPS"},
    mg: {"a": "ek", "an": "ek", "the": "", "and": "ani", "or": "kinwa", "of": "che", "in": "madhe", "to": "sathi", "for": "sathi", "from": "kadun", "on": "var", "at": "ithe", "by": "dware", "with": "sobat", "without": "shivay", "is": "aahe", "are": "aahet", "was": "hote", "were": "hote", "be": "asel", "not": "nahi", "no": "nahi", "all": "sarva", "any": "kontehi", "more": "ajun", "new": "navin", "your": "tumche", "you": "tumhi", "our": "amche", "my": "mazhe", "this": "he", "that": "te", "here": "ithe", "now": "ata", "only": "fakt", "yet": "ajun", "will": "hoil", "can": "shakta", "must": "avashyak", "how": "kase", "what": "kay", "why": "ka", "when": "kadhi", "where": "kuthe", "if": "jar", "as": "pramane", "its": "tyache", "has": "aahe", "have": "aahet", "been": "zale", "into": "madhe", "after": "nantar", "before": "aadhi", "about": "baddal", "also": "tasach", "under": "antargat", "across": "sarvatra", "until": "paryant", "every": "pratyek", "each": "pratyek", "one": "ek", "two": "don", "three": "teen", "four": "char", "five": "pach", "six": "saha", "zero": "shunya", "per": "prati", "via": "dware", "yes": "hoy", "off": "band", "back": "parat", "home": "mukhyaprishtha", "open": "ughada", "close": "band", "closed": "band", "next": "pudhcha", "previous": "magcha", "first": "pahila", "last": "shevatche", "above": "varil", "below": "khalil", "both": "donhi", "other": "itar", "same": "sarkhe", "such": "ase", "real": "khare", "time": "vel", "day": "divas", "days": "divas", "hour": "tas", "hours": "tas", "minute": "minute", "minutes": "minute", "today": "aaj", "week": "athavda", "month": "mahina", "year": "varsha", "live": "live", "current": "sadhyache", "latest": "navin", "total": "ekun", "count": "sankhya", "score": "score", "rate": "rate kara", "risk": "dhoka", "high": "uchcha", "medium": "madhyam", "low": "kami", "critical": "atigambhir", "urgent": "tatkal", "pending": "pralambit", "active": "sakriya", "inactive": "band", "ready": "tayar", "loading": "load hot aahe", "saving": "save hot aahe", "saved": "save kelele", "save": "save kara", "edit": "edit", "editable": "editable", "update": "update kara", "updated": "update zale", "updates": "updates", "delete": "delete", "remove": "kadha", "clear": "spashta", "reset": "reset kara", "refresh": "refresh kara", "search": "shodha", "filter": "filter", "filters": "filters", "select": "nivda", "selected": "nivadlele", "choose": "nivda", "pick": "nivda", "apply": "lagu kara", "submit": "submit kara", "submitted": "nondavle", "send": "pathva", "sent": "pathavle", "confirm": "confirm", "confirmed": "confirm zale", "cancel": "radda kara", "show": "dakhva", "hide": "lapva", "view": "paha", "see": "paha", "check": "tapasa", "verify": "padtala", "verified": "satyapit", "unverified": "asatyapit", "upload": "upload kara", "uploaded": "upload zale", "attach": "joda", "attached": "jodlele", "attachment": "file", "attachments": "files", "photo": "photo", "photos": "photos", "image": "photo", "images": "photos", "file": "nondva", "click": "click kara", "tap": "tap kara", "enter": "taka", "type": "liha", "speak": "bola", "spoken": "bollele", "talk": "bola", "listen": "aika", "listening": "aikat aahe", "record": "record kara", "recording": "recording", "start": "suru kara", "stop": "thambva", "again": "punha", "resume": "punha suru kara", "retry": "punha prayatna kara", "export": "export", "download": "download", "copy": "copy kara", "share": "share kara", "menu": "menu", "navigation": "navigation", "toggle": "badla", "theme": "theme", "themes": "themes", "light": "light", "dark": "dark", "language": "bhasha", "marathi": "Marathi", "hindi": "Hindi", "hinglish": "Hinglish", "minglish": "Minglish", "english": "English", "senior": "jyeshtha", "mode": "mode", "text": "majkur", "voice": "awaaz", "audio": "audio", "microphone": "mic", "mic": "mic", "transcript": "transcript", "chat": "chat", "message": "sandesh", "messages": "sandesh", "reply": "uttar", "question": "prashna", "answer": "uttar", "details": "tapshil", "detail": "tapshil", "summary": "saransh", "description": "varnan", "notes": "nondi", "note": "nond", "reason": "karan", "reasoning": "tark", "explain": "spashta kara", "explainability": "spashtikaran", "evidence": "purava", "proof": "purava", " precedents": "magil udaharan", "precedents": "magil udaharan", "similar": "saman", "duplicate": "duplicate", "duplicates": "duplicates", "cluster": "samuh", "clusters": "samuh", "group": "gat", "groups": "gat", "grouped": "ekatrit", "incident": "ghatna", "incidents": "ghatna", "hotspot": "hotspot", "heatmap": "heatmap", "radar": "radar", "alert": "suchana", "alerts": "suchana", "notification": "suchana", "notifications": "suchana", "email": "email", "phone": "phone", "mobile": "mobile", "number": "kramank", "name": "naav", "full": "poorna", "user": "vaparkarta", "account": "khate", "profile": "profile", "password": "password", "login": "login", "logout": "logout", "sign": "sign", "signed": "sign zale", "register": "nondni kara", "registration": "nondni", "auth": "pramanikaran", "secure": "surakshit", "security": "suraksha", "privacy": "gopaniyata", "private": "khajgi", "protected": "sanrakshit", "protection": "sanrakshan", "confidential": "gopaniya", "sensitive": "sanvedanshil", "identity": "olakh", "hidden": "lapavlele", "masked": "masked", "unmask": "olakh ughada", "vault": "vault", "encrypted": "encrypted", "encryption": "encryption", "audit": "audit", "ledger": "nondvahi", "chain": "sakhli", "hash": "hash", "integrity": "akhandata", "log": "nond", "logs": "nondi", "trace": "trace", "traces": "traces", "span": "nond", "spans": "nondi", "session": "satra", "citizen": "nagrik", "citizens": "nagrik", "officer": "adhikari", "officers": "adhikari", "supervisor": "paryavekshak", "admin": "prashasak", "liaison": "samanvay", "worker": "kamgar", "crew": "pathak", "field": "field", "team": "pathak", "staff": "karmachari", "employee": "karmachari", "human": "manvi", "humans": "manav", "review": "tapasni", "reviewer": "samikshak", "portal": "portal", "command": "command", "center": "kendra", "centre": "kendra", "dashboard": "dashboard", "queue": "rang", "triage": "vargikaran", "analytics": "vishleshan", "directory": "nirdeshika", "settings": "settings", "policy": "dhoran", "rule": "niyam", "rules": "niyam", "gate": "dwar", "master": "mukhya", "deterministic": "nishchit", "mandatory": "anivarya", "strictly": "kadakpane", "blocked": "tumblele", "allowed": "parvangi", "auto": "apoap", "automatic": "swayanchalit", "automated": "swayanchalit", "autonomous": "swayatta", "agent": "agent", "agents": "agents", "agentic": "agentic", "assistant": "sahayyak", "ai": "AI", "model": "model", "pipeline": "pipeline", "confidence": "khatri", "sentiment": "bhavna", "priority": "prathmikta", "urgency": "tatdi", "severity": "tivrata", "status": "sthiti", "stage": "tappa", "step": "payri", "progress": "pragati", "history": "itihas", "timeline": "velapatrak", "sla": "SLA", "deadline": "mudat", "breach": "ullanghan", "overdue": "mudatbahya", "escalate": "varishthankade pathva", "escalated": "varishthankade pathavle", "escalation": "varishtha", "grievance": "takrar", "grievances": "takrari", "complaint": "takrar", "complaints": "takrari", "ticket": "takrar", "tickets": "takrari", "case": "prakaran", "cases": "prakarane", "report": "takrar", "reports": "takrari", "problem": "problem", "problems": "problems", "issue": "problem", "issues": "problems", "draft": "draft", "drafts": "drafts", "intake": "nondni", "category": "prakar", "categories": "prakar", "subcategory": "upprakar", "department": "vibhag", "departments": "vibhag", "dept": "vibhag", "work": "kaam", "order": "adesh", "orders": "adesh", "task": "kaam", "tasks": "kame", "assign": "nema", "assigned": "nemlele", "assignee": "adhikari", "dispatch": "pathva", "dispatched": "pathavle", "accepted": "accept zale", "resolved": "solve zali", "resolution": "nivaran", "redressal": "nivaran", "complete": "poorna", "completed": "poorna zale", "completion": "poornata", "repair": "durusti", "dispute": "vaad", "disputed": "punha ughadle", "reopen": "punha ughada", "reopened": "punha ughadle", "feedback": "abhipray", "rating": "rating", "satisfied": "samadhani", "webhook": "webhook", "webhooks": "webhooks", "sync": "sync", "synced": "sync zale", "stream": "stream", "api": "API", "public": "sarvajanik", "transparency": "pardarshakta", "district": "jilha", "city": "shahar", "town": "gavat", "rural": "gramin", "municipal": "nagarpalika", "location": "thikan", "locations": "thikane", "locality": "parisar", "area": "parisar", "ward": "prabhag", "wards": "prabhag", "landmark": "khun", "taluka": "taluka", "talukas": "taluke", "map": "nakasha", "pin": "pin", "pins": "pins", "grid": "grid", "layer": "thar", "layers": "thar", "tilt": "jhukva", "flat": "sapat", "relief": "ubharta", "explode": "vegle kara", "join": "joda", "border": "seema", "borders": "seema", "boundary": "seema", "boundaries": "seema", "river": "nadi", "rivers": "nadya", "highway": "mahamarg", "highways": "mahamarg", "rail": "railway", "railway": "railway", "road": "rasta", "roads": "raste", "water": "pani", "supply": "puravtha", "leak": "galti", "leakage": "galti", "drain": "gatar", "drainage": "sandpani", "waste": "kachra", "garbage": "kachra", "sanitation": "swachhata", "toilet": "shauchalay", "electricity": "vij", "power": "vij", "wire": "wire", "streetlight": "pathdiva", "pothole": "khadda", "potholes": "khadde", "damaged": "kharab", "broken": "tutlele", "exposed": "ughadi", "dirty": "ghan", "school": "shala", "health": "arogya", "hospital": "davakhana", "clinic": "davakhana", "ration": "ration", "certificate": "pramanpatra", "pension": "pension", "bus": "bus", "transport": "parivahan", "agriculture": "krishi", "flood": "pur", "storm": "vadal", "disaster": "apatti", "police": "police", "safety": "suraksha", "women": "mahila", "child": "bal", "harassment": "chhedchhad", "revenue": "mahsul", "education": "shikshan", "animal": "pashu", "food": "anna", "social": "samajik", "justice": "nyay", "cell": "kaksh", "unit": "unit", "hub": "kendra", "zone": "ksetra", "sector": "sector", "corridor": "marg", "north": "uttar", "south": "dakshin", "east": "purva", "west": "pashchim", "central": "madhya", "old": "june", "market": "bazaar", "bazaar": "bazaar", "junction": "junction", "circle": "circle", "belt": "patta", "village": "gav", "commercial": "vyavsayik", "residential": "nivasi", "industrial": "audyogik", "planned": "niyojit", "civic": "nagari", "core": "mukhya", "heritage": "varsa", "colleges": "colleges", "ring": "ring", "park": "udyan", "garden": "bag", "forest": "van", "plateau": "pathar", "historic": "aitihasik", "fort": "killa", "upland": "unchvata", "confluence": "sangam", "gateway": "dwar", "transit": "vahtuk", "entry": "pravesh", "growth": "vikas", "hello": "namaskar", "welcome": "swagat", "please": "krupaya", "thank": "dhanyavad", "thanks": "dhanyavad", "help": "madat", "support": "madat", "error": "truti", "failed": "ayashasvi", "success": "yashasvi", "warning": "ishara", "info": "mahiti", "list": "yadi", "table": "takta", "page": "prishtha", "button": "button", "form": "form", "forms": "forms", "instant": "turant", "fast": "vegvan", "smart": "smart", "simple": "sope", "easy": "sope", "safe": "surakshit", "free": "mofat", "optional": "aichhik", "required": "avashyak", "invalid": "chukiche", "valid": "vaidh", "found": "sapadle", "missing": "gahal", "none": "kahi nahi", "empty": "rikame", "matched": "jullele", "matching": "julnare", "detected": "olakhlele", "proposed": "suchavlele", "connected": "jodlele", "offline": "offline", "online": "online", "server": "server", "database": "database", "data": "mahiti", "personal": "vaiyaktik", "actor": "karta", "action": "kruti", "actions": "kruti", "decision": "nirnay", "decisions": "nirnay", "outcome": "nikal", "result": "nikal", "results": "nikal", "percent": "takke", "avg": "sarasari", "average": "sarasari", "compliance": "anupalan", "target": "lakshya", "accountability": "jababdari", "accountable": "jababdar", "fair": "nyayya", "bias": "pakshpat", "guest": "atithi", "continue": "pudhe ja", "create": "tayar kara", "manage": "vyavasthapan kara", "track": "track kara", "tracking": "tracking", "tracker": "tracker", "inspect": "tapasa", "monitor": "nirikshan kara", "watch": "paha", "follow": "follow kara", "solve": "sodva", "resolve": "sodva", "filed": "nondavle", "filing": "nondni", "separate": "vegli", "quick": "jalad", "global": "sarva", "local": "sthanik", "official": "adhikrut", "authorized": "adhikrut", "authorised": "adhikrut", "timestamp": "vel", "date": "tarikh", "id": "ID", "code": "code", "key": "key", "token": "token", "role": "bhumika", "scope": "vyapti", "route": "marg", "routed": "pathavle", "routing": "vatap", "redirect": "redirect", "overview": "adhava", "insights": "mahiti", "metrics": "akdevari", "stats": "akdevari", "idle": "nishkriya", "busy": "vyasta", "available": "upalabdha", "unavailable": "anupalabdha", "enabled": "suru", "disabled": "band", "allow": "parvangi dya", "block": "rokha", "denied": "nakarle", "access": "pravesh", "contact": "sampark", "address": "patta", "channel": "madhyam", "whatsapp": "WhatsApp", "sms": "SMS", "probe": "tapasni", "run": "chalva", "test": "chachni", "preferences": "pasanti", "guide": "margadarshak", "notice": "suchana", "platform": "vyaspith", "system": "pranali", "network": "network", "cloud": "cloud", "web": "web", "site": "sthal", "need": "garaj", "needs": "garaj aahe", "clearly": "spashtapane", "naturally": "sahajpane", "directly": "thait", "automatically": "apoap", "instantly": "turant", "go": "ja", "return": "parat ja", "exit": "baher", "left": "davikade", "right": "ujvikade", "up": "var", "down": "khali", "top": "var", "bottom": "khali", "newnivaran": "NewNivaran", "sahayak": "Sahayak", "nanded": "Nanded", "ardhapur": "Ardhapur", "mudkhed": "Mudkhed", "bhokar": "Bhokar", "biloli": "Biloli", "degloor": "Degloor", "kandhar": "Kandhar", "loha": "Loha", "naigaon": "Naigaon", "hadgaon": "Hadgaon", "kinwat": "Kinwat", "mahur": "Mahur", "dharmabad": "Dharmabad", "umri": "Umri", "himayatnagar": "Himayatnagar", "mukhed": "Mukhed", "hingoli": "Hingoli", "yavatmal": "Yavatmal", "parbhani": "Parbhani", "latur": "Latur", "telangana": "Telangana", "karnataka": "Karnataka", "godavari": "Godavari", "penganga": "Penganga", "vazirabad": "Vazirabad", "cidco": "CIDCO", "taroda": "Taroda", "itwara": "Itwara", "shivaji": "Shivaji", "nagar": "Nagar", "anand": "Anand", "bhagya": "Bhagya", "gokul": "Gokul", "ganesh": "Ganesh", "kautha": "Kautha", "waghala": "Waghala", "asarjan": "Asarjan", "vishnu": "Vishnu", "mondha": "Mondha", "malegaon": "Malegaon", "airport": "Airport", "maharashtra": "Maharashtra", "gis": "GIS", "langgraph": "LangGraph", "chains": "sakhlya", "tamper": "chhedchhad", "evident": "abhedya", "tamper-evident": "chhedchhad-abhedya", "notify": "suchana dya", "auto-notify": "apoap suchana", "pre-breach": "ullanghanpurva", "explorer": "explorer", "sha-256": "SHA-256", "sha": "SHA", "pdf": "PDF", "ui": "UI", "url": "URL", "otp": "OTP", "gps": "GPS"}
  };

  const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEXTAREA", "CODE", "PRE"]);
  const PROTECTED_TOKEN_RE = /^(?:GRV-|WO-|INC-|OFF-|FW-|CIT-|DRAFT-|D\d{3}|C\d{3}|Officer1$|SH-\d+|[0-9.:/%+,-]+$)/i;
  const FULL_PROTECTED_ID_RE = /^(?:GRV-[A-Z0-9-]+|WO-[A-Z0-9-]+|INC-[A-Z0-9-]+|OFF-[A-Z0-9-]+|FW-[A-Z0-9-]+|CIT-[A-Z0-9-]+|DRAFT-[A-Z0-9-]+|D\d{3}|C\d{3}|Officer1|SH-\d+|[0-9.:/%+,-]+)$/i;
  const URL_OR_EMAIL_RE = /(?:https?:\/\/\S+|[\w.+-]+@[\w-]+\.[\w.-]+)/gi;
  const WORD_RE = /\b[A-Za-z][A-Za-z0-9]*\b/g;

  // Phonetic Latin -> Devanagari fallback so ZERO stray English words appear in Marathi/Hindi
  const CONS = {
    ksh: "क्ष", gya: "ज्ञ", chh: "छ", kh: "ख", gh: "घ", ch: "च", jh: "झ",
    th: "थ", dh: "ध", ph: "फ", bh: "भ", sh: "श", zh: "झ", ng: "ंग",
    k: "क", g: "ग", c: "क", j: "ज", t: "त", d: "द", n: "न", p: "प",
    f: "फ", b: "ब", m: "म", y: "य", r: "र", l: "ल", v: "व", w: "व",
    s: "स", h: "ह", z: "ज़", q: "क", x: "क्स"
  };
  const VOW_IND = { aa: "आ", ai: "ऐ", au: "औ", ee: "ई", oo: "ऊ", a: "अ", e: "ए", i: "इ", o: "ओ", u: "उ" };
  const VOW_MAT = { aa: "ा", ai: "ै", au: "ौ", ee: "ी", oo: "ू", a: "ा", e: "े", i: "ि", o: "ो", u: "ु" };

  function latinToDevanagari(word) {
    if (!word || !/[A-Za-z]/.test(word)) return word;
    if (PROTECTED_TOKEN_RE.test(word)) return word;
    const s = word.toLowerCase();
    // Single uppercase acronym letters (e.g. AI, UI, ID, HQ) -> pronounce cleanly
    if (/^[A-Z]{2,5}$/.test(word)) {
      const letterMap = {
        A: "ए", B: "बी", C: "सी", D: "डी", E: "ई", F: "एफ", G: "जी", H: "एच", I: "आय",
        J: "जे", K: "के", L: "एल", M: "एम", N: "एन", O: "ओ", P: "पी", Q: "क्यू", R: "आर",
        S: "एस", T: "टी", U: "यू", V: "व्ही", W: "डब्ल्यू", X: "एक्स", Y: "वाय", Z: "झेड"
      };
      return word.split("").map((ch) => letterMap[ch] || ch).join("");
    }
    let out = "";
    let i = 0;
    let afterCons = false;
    while (i < s.length) {
      const c3 = s.slice(i, i + 3);
      const c2 = s.slice(i, i + 2);
      const c1 = s[i];
      if (CONS[c3]) {
        if (afterCons) out += "्";
        out += CONS[c3];
        i += 3; afterCons = true; continue;
      }
      if (CONS[c2]) {
        if (afterCons) out += "्";
        out += CONS[c2];
        i += 2; afterCons = true; continue;
      }
      if (VOW_IND[c2]) {
        out += afterCons ? VOW_MAT[c2] : VOW_IND[c2];
        i += 2; afterCons = false; continue;
      }
      if (CONS[c1]) {
        if (afterCons) out += "्";
        out += CONS[c1];
        i += 1; afterCons = true; continue;
      }
      if (VOW_IND[c1]) {
        if (afterCons) {
          if (c1 !== "a" || i === s.length - 1) out += VOW_MAT[c1];
        } else {
          out += VOW_IND[c1];
        }
        i += 1; afterCons = false; continue;
      }
      out += c1;
      i += 1; afterCons = false;
    }
    return out;
  }

  function normalizeLang(raw) {
    const v = String(raw || "en").trim().toLowerCase();
    if (v === "hl" || v === "hg" || v === "hinglish") return "hg";
    if (v === "ml" || v === "mg" || v === "minglish") return "mg";
    if (v.startsWith("mr")) return "mr";
    if (v.startsWith("hi")) return "hi";
    return "en";
  }

  function translateText(raw, langInput) {
    const lang = normalizeLang(langInput);
    if (lang === "en" || raw == null) return raw;
    const str = String(raw);
    const trimmed = str.trim();
    if (!trimmed) return str;
    if (!/[A-Za-z]/.test(trimmed)) return str;

    // 1. Exact phrase hit (O(1))
    const exact = PHRASES[trimmed];
    if (exact && exact[lang]) {
      return str.replace(trimmed, exact[lang]);
    }
    if (FULL_PROTECTED_ID_RE.test(trimmed)) return str;

    // 2. Preserve URLs & emails while replacing longest phrases + all words
    const savedTokens = [];
    let out = str.replace(URL_OR_EMAIL_RE, (m) => {
      const tok = `\uE000${savedTokens.length}\uE001`;
      savedTokens.push(m);
      return tok;
    });

    for (let i = 0; i < PHRASE_KEYS.length; i++) {
      const k = PHRASE_KEYS[i];
      if (out.includes(k) && PHRASES[k][lang]) {
        out = out.split(k).join(PHRASES[k][lang]);
      }
    }

    if (lang === "mr" || lang === "hi") {
      out = out
        .replace(/\be\.g\./gi, lang === "mr" ? "उदा." : "जैसे")
        .replace(/\bAI_SYSTEM_DEMO\b/g, lang === "mr" ? "एआय प्रणाली (डेमो)" : "एआई सिस्टम (डेमो)")
        .replace(/\bAI_SYSTEM\b/g, lang === "mr" ? "एआय प्रणाली" : "एआई सिस्टम")
        .replace(/\bHUMAN_OFFICER\b/g, lang === "mr" ? "मानवी अधिकारी" : "मानव अधिकारी")
        .replace(/\bNOT_RESOLVED\b/g, lang === "mr" ? "अद्याप अनिर्णित" : "समाधान बाकी")
        .replace(/\bSYNTHETIC_DEMO\b/g, lang === "mr" ? "संदर्भ नमुना" : "संदर्भ नमूना")
        .replace(/\b2D\b/g, lang === "mr" ? "२डी" : "2डी")
        .replace(/\b3D\b/g, lang === "mr" ? "३डी" : "3डी")
        .replace(/\bof\s+(\d+)\s+live cases\b/gi, lang === "mr" ? "एकूण $1 थेट प्रकरणांपैकी" : "कुल $1 लाइव मामलों में से")
        .replace(/\bReport\s+(D\d{3})\s+Issue\s*→?/gi, lang === "mr" ? "$1 विभागाकडे तक्रार करा →" : "$1 विभाग में शिकायत करें →")
        .replace(/\bArchive Reference:\s*(\d+)\s+cases\s*\((\d+)\s+resolved\)/gi, lang === "mr" ? "ऐतिहासिक संदर्भ: $1 तक्रारी ($2 सोडवलेल्या)" : "ऐतिहासिक संदर्भ: $1 मामले ($2 हल)")
        .replace(/\b(\d+)%\s+Resolved\s*\((\d+)\/(\d+)\)/gi, lang === "mr" ? "$1% निराकरण ($2/$3)" : "$1% समाधान ($2/$3)")
        .replace(/\bAvg SLA:\s*(\d+(?:\.\d+)?)\s*days\b/gi, lang === "mr" ? "सरासरी मुदत: $1 दिवस" : "औसत समय-सीमा: $1 दिन")
        .replace(/\b(\d+)\s+open\s*\/\s*(\d+)\s+resolved\s*\((\d+)\s+total\)/gi, lang === "mr" ? "$1 सुरू / $2 सोडवलेले (एकूण $3)" : "$1 खुले / $2 हल (कुल $3)")
        .replace(/\b2\. Wards in\s+([A-Za-z]+)\s*\(Separate List\)/gi, lang === "mr" ? "२. $1 मधील प्रभाग (स्वतंत्र यादी)" : "2. $1 के वार्ड (अलग सूची)")
        .replace(/\bReport Issue in\s+([A-Za-z]+)(?:\s*\(([^)]+)\))?/gi, lang === "mr" ? "$1 ($2) साठी तक्रार नोंदवा" : "$1 ($2) में शिकायत दर्ज करें")
        .replace(/\bJoined\s+(\d+)\s+cases\b/gi, lang === "mr" ? "$1 तक्रारी जोडल्या" : "$1 मामले जुड़े")
        .replace(/\bGrouped\s+with\s+(\d+)\s+nearby\s+citizen\s+reports?\b/gi, lang === "mr" ? "जवळच्या $1 इतर नागरिक तक्रारींशी जोडलेले" : "पास की $1 अन्य नागरिक शिकायतों से जोड़ा गया")
        .replace(/\b(\d+)\s+Citizens\s+Preserved\b/gi, lang === "mr" ? "$1 नागरिकांची ओळख सुरक्षित" : "$1 नागरिकों की पहचान सुरक्षित")
        .replace(/\b(\d+)\s+image\(s\)\s+sent\s+directly\s+to\s+citizen\s+grievance\s+([A-Z0-9-]+)!?/gi, lang === "mr" ? "$1 फोटो थेट नागरिकांच्या तक्रार $2 वर पाठवले!" : "$1 छवि सीधे नागरिक शिकायत $2 पर भेजी गई!")
        .replace(/\bApply\s+Location\s*\(([^)]+)\)/gi, lang === "mr" ? "ठिकाण निश्चित करा ($1)" : "स्थान लागू करें ($1)")
        .replace(/\b(\d+)\s+wards\b/gi, lang === "mr" ? "$1 प्रभाग" : "$1 वार्ड")
        .replace(/\bMobile\s+Verified\b/gi, lang === "mr" ? "मोबाईल क्रमांक पडताळला" : "मोबाइल नंबर सत्यापित")
        .replace(/\bValid\s+\+91\s+Indian\s+Mobile\b/gi, lang === "mr" ? "वैध +९१ भारतीय मोबाईल" : "वैध +91 भारतीय मोबाइल")
        .replace(/\s+&\s+/g, lang === "mr" ? " व " : " एवं ")
        .replace(/\b([A-Za-z]+)\s+Taluka\b/gi, lang === "mr" ? "$1 तालुका" : "$1 तालुका")
        .replace(/\b([A-Za-z]+)\s+District\b/gi, lang === "mr" ? "$1 जिल्हा" : "$1 जिला")
        .replace(/\b(\d+)h\b/g, lang === "mr" ? "$1 तास" : "$1 घंटे");
    }

    if (lang === "mr" || lang === "hi") {
      out = out
        .replace(/\b(\d+)d\b/gi, lang === "mr" ? "$1 दिवस" : "$1 दिन")
        .replace(/\b(\d+)m\b/gi, "$1 मि.")
        .replace(/\b(\d+)s\b/gi, "$1 से.")
        .replace(/([A-Za-z]+)'s\b/g, "$1");
    }

    const map = WORD_MAPS[lang];
    if (map) {
      const lookupStem = (lw) => {
        if (lw in map) return map[lw];
        if (lw.endsWith("ies") && lw.slice(0, -3) + "y" in map) return map[lw.slice(0, -3) + "y"];
        if (lw.endsWith("es") && lw.slice(0, -2) in map) return map[lw.slice(0, -2)];
        if (lw.endsWith("s") && lw.length > 3 && lw.slice(0, -1) in map) return map[lw.slice(0, -1)];
        if (lw.endsWith("ed") && lw.length > 4) {
          if (lw.slice(0, -2) in map) return map[lw.slice(0, -2)];
          if (lw.slice(0, -1) in map) return map[lw.slice(0, -1)];
        }
        if (lw.endsWith("ing") && lw.length > 5) {
          if (lw.slice(0, -3) in map) return map[lw.slice(0, -3)];
          if (lw.slice(0, -3) + "e" in map) return map[lw.slice(0, -3) + "e"];
        }
        if (lw.endsWith("ly") && lw.length > 4 && lw.slice(0, -2) in map) return map[lw.slice(0, -2)];
        return null;
      };
      out = out.replace(WORD_RE, (w) => {
        if (PROTECTED_TOKEN_RE.test(w)) return w;
        const low = w.toLowerCase();
        const found = lookupStem(low);
        if (found !== null) return found;
        if (lang === "mr" || lang === "hi") return latinToDevanagari(w);
        return w;
      });
    }

    // Clean stray spacing left by dropped English articles ("the")
    out = out.replace(/ \(\)/g, "").replace(/  +/g, " ");
    if (savedTokens.length) {
      out = out.replace(/\uE000(\d+)\uE001/g, (_, idx) => savedTokens[Number(idx)] || "");
    }
    return out;
  }

  const ORIGINALS = new WeakMap();
  const LAST_RENDERED = new WeakMap();
  const ATTR_ORIGINALS = new WeakMap();
  const ATTR_LAST = new WeakMap();
  let _busy = false;

  function shouldSkipEl(el) {
    if (!el || el.nodeType !== 1) return true;
    if (SKIP_TAGS.has(el.tagName)) return true;
    if (el.classList && (
      el.classList.contains("material-symbols-outlined") ||
      el.classList.contains("lang-btn") ||
      el.classList.contains("voice-lang-btn")
    )) return true;
    if (el.hasAttribute && (el.hasAttribute("data-nn-lang") || el.hasAttribute("data-lang"))) return true;
    if (el.closest && el.closest("[data-nn-no-translate='1'], .material-symbols-outlined")) return true;
    return false;
  }

  function translateElement(root, langInput) {
    if (!root || _busy) return;
    const lang = normalizeLang(langInput || localStorage.getItem("nn_lang") || "en");
    _busy = true;
    try {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
      let node;
      while ((node = walker.nextNode())) {
        const parent = node.parentElement;
        if (!parent || shouldSkipEl(parent)) continue;
        const curVal = node.nodeValue || "";
        // If dynamic JS replaced this text node with new content, refresh its English baseline
        if (!ORIGINALS.has(node) || (LAST_RENDERED.has(node) && curVal !== LAST_RENDERED.get(node))) {
          ORIGINALS.set(node, curVal);
        }
        const base = ORIGINALS.get(node) || "";
        const nextVal = lang === "en" ? base : translateText(base, lang);
        if (curVal !== nextVal) node.nodeValue = nextVal;
        LAST_RENDERED.set(node, nextVal);
      }

      const targets = root.querySelectorAll
        ? root.querySelectorAll("input[placeholder], textarea[placeholder], [aria-label], [title], input[type='button'], input[type='submit']")
        : [];
      for (let i = 0; i < targets.length; i++) {
        const el = targets[i];
        if (shouldSkipEl(el)) continue;
        if (!ATTR_ORIGINALS.has(el)) {
          ATTR_ORIGINALS.set(el, {
            ph: el.getAttribute("placeholder"),
            aria: el.getAttribute("aria-label"),
            title: el.getAttribute("title"),
            val: (el.tagName === "INPUT" && (el.type === "button" || el.type === "submit")) ? el.value : null
          });
          ATTR_LAST.set(el, {});
        }
        const saved = ATTR_ORIGINALS.get(el);
        const last = ATTR_LAST.get(el);
        if (saved.ph != null) {
          const cur = el.getAttribute("placeholder");
          if (last.ph !== undefined && cur !== last.ph) saved.ph = cur;
          const nxt = lang === "en" ? saved.ph : translateText(saved.ph, lang);
          if (cur !== nxt) el.setAttribute("placeholder", nxt);
          last.ph = nxt;
        }
        if (saved.aria != null) {
          const cur = el.getAttribute("aria-label");
          if (last.aria !== undefined && cur !== last.aria) saved.aria = cur;
          const nxt = lang === "en" ? saved.aria : translateText(saved.aria, lang);
          if (cur !== nxt) el.setAttribute("aria-label", nxt);
          last.aria = nxt;
        }
        if (saved.title != null) {
          const cur = el.getAttribute("title");
          if (last.title !== undefined && cur !== last.title) saved.title = cur;
          const nxt = lang === "en" ? saved.title : translateText(saved.title, lang);
          if (cur !== nxt) el.setAttribute("title", nxt);
          last.title = nxt;
        }
        if (saved.val != null) {
          const cur = el.value;
          if (last.val !== undefined && cur !== last.val) saved.val = cur;
          const nxt = lang === "en" ? saved.val : translateText(saved.val, lang);
          if (cur !== nxt) el.value = nxt;
          last.val = nxt;
        }
      }
    } finally {
      _busy = false;
    }
  }

  function translateAll(langInput) {
    if (!document.body) return;
    translateElement(document.body, langInput);
  }

  window.NewNivaranI18n = {
    translateText,
    translateElement,
    translateAll,
    latinToDevanagari,
    normalizeLang,
    phraseCount: PHRASE_KEYS.length,
    wordCount: Object.keys(WORD_MAPS.mr).length
  };
})();
