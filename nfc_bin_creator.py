import streamlit as st
import ndef
import nfc_core
from nfc_core import NtagSeries
import io

st.set_page_config(
    page_title="NFC Wizard 3.0",
    page_icon="🔮",
    layout="centered"
)

# --- Session State ---
if 'records' not in st.session_state:
    st.session_state['records'] = []

# --- Header & Configuration ---
st.set_page_config(page_title="NFC Bin Creator", page_icon="🔮")
st.title("🔮 NFC Bin Creator")

# Top Controls Row
c_conf1, c_conf2, c_conf3 = st.columns([0.3, 0.5, 0.2])

with c_conf1:
    tag_type = st.selectbox(
        "Tag Type",
        options=[NtagSeries.NTAG213, NtagSeries.NTAG215, NtagSeries.NTAG216],
        index=1, # Default NTAG215
        label_visibility="collapsed"
    )
    st.caption(f"Max: {NtagSeries.MEMORY_SIZE[tag_type]} bytes")

with c_conf2:
    output_name = st.text_input(
        "Filename", 
        value=f"ntag_{tag_type.lower()}_dump", 
        placeholder="filename",
        label_visibility="collapsed"
    )
    st.caption("Output Filename (.bin)")

with c_conf3:
    if st.button("🗑️ Clear", type="primary"):
        st.session_state['records'] = []
        st.rerun()

# --- Record Builder ---
st.divider()
tab1, tab2, tab3, tab4 = st.tabs(["📝 Text", "🔗 URI", "📶 WiFi", "📱 Apps"])

with tab1:
    with st.form("text_form", clear_on_submit=True):

        text_content = st.text_input("Content", placeholder="Hello World")
        text_lang = st.text_input("Language", value="en", max_chars=2)
        if st.form_submit_button("Add Text Record"):
            if text_content:
                st.session_state['records'].append({
                    'type': 'text',
                    'content': text_content,
                    'lang': text_lang
                })
                st.rerun()

with tab2:
    st.markdown("### URI Generator")
    
    # Define Protocols
    protocols = {
        "https://": "Website (HTTPS)",
        "http_unsecure://": "Website (HTTP)",
        "tel:": "Phone Number",
        "mailto:": "Email",
        "sms:": "SMS",
        "geo:": "Location",
        "facetime:": "FaceTime (Video)",
        "facetime-audio:": "FaceTime (Audio)",
        "https://wa.me/": "WhatsApp"
    }
    
    c1, c2 = st.columns([0.35, 0.65])
    
    with c1:
        prefix = st.selectbox(
            "Protocol", 
            options=list(protocols.keys()),
            format_func=lambda x: f"{protocols[x]}",
            label_visibility="collapsed"
        )
        
    with c2:
        placeholder_map = {
            "https://": "example.com",
            "http_unsecure://": "example.com",
            "tel:": "+1 555 123 4567",
            "mailto:": "user@example.com",
            "sms:": "+1 555 123 4567",
            "geo:": "40.7128, -74.0060",
            "facetime:": "user@example.com",
            "facetime-audio:": "user@example.com",
            "https://wa.me/": "15551234567"
        }
        
        # Clear input if protocol changes
        if 'last_uri_prefix' not in st.session_state:
            st.session_state['last_uri_prefix'] = prefix
        
        if st.session_state['last_uri_prefix'] != prefix:
            st.session_state['last_uri_prefix'] = prefix
        
        # Use prefix as part of key to force completely fresh widget on protocol change
        user_input = st.text_input(
            "Value", 
            value="",
            placeholder=placeholder_map.get(prefix, "Enter value"),
            key=f"uri_input_noform_{prefix}",
            label_visibility="collapsed"
        )

    # Logic to clean input if user pasted full link
    clean_input = user_input.strip()
    if clean_input.startswith(prefix):
        clean_input = clean_input[len(prefix):]
    
    # Adjust protocol for unsecure http
    final_prefix = prefix
    if prefix == "http_unsecure://":
        final_prefix = "http://"
    
    # Validations
    valid_input = len(clean_input) > 0
    
    if st.button("Add URI Record", type="primary"):
        if valid_input:
            final_uri = final_prefix + clean_input
            st.session_state['records'].append({
                'type': 'uri',
                'content': final_uri
            })
            st.success("Record Added!")
            st.rerun()
        else:
            st.error("Please enter a valid value.")

with tab3:
    with st.form("wifi_form", clear_on_submit=True):
        st.markdown("**WiFi Connection**")
        ssid = st.text_input("Network Name (SSID)")
        password = st.text_input("Password", type="password")
        auth_type = st.selectbox("Security", ["WPA/WPA2", "WPA2", "WPA", "Open"])
        
        if st.form_submit_button("Add WiFi Record"):
            if ssid:
                st.session_state['records'].append({
                    'type': 'wifi',
                    'ssid': ssid,
                    'password': password,
                    'auth': auth_type
                })
                st.rerun()
            else:
                st.error("SSID is required.")

with tab4:
    # Split into 3 Categories
    cat_tab1, cat_tab2, cat_tab3 = st.tabs(["🌎 Universal", "🤖 Android", " iPhone"])
    
    app_choice = None
    app_payload = None
    app_type_code = 'uri'
    category_context = None

    # --- Universal Apps ---
    with cat_tab1:
        st.caption("Apps that use standard schemas working on both platforms (if installed).")
        univ_app = st.selectbox("Select App", [
            "- Select -",
            "Instagram",
            "TikTok",
            "WhatsApp",
            "Telegram",
            "Twitter / X",
            "Facebook",
            "Twitch",
            "Spotify",
            "Netflix"
        ], key="univ_select")
        
        if univ_app != "- Select -":
            app_choice = univ_app
            category_context = "Universal"

    # --- Android Apps ---
    with cat_tab2:
        st.caption("Android-specific intents and standard behavior.")
        android_app = st.selectbox("Select Android App", [
            "- Select -",
            "Force App Launch (AAR)",
            "YouTube (Native)",
            "Shazam"
        ], key="android_select")
        
        if android_app != "- Select -":
            app_choice = android_app
            category_context = "Android"

    # --- iPhone Apps ---
    with cat_tab3:
        st.caption("iOS-specific URL schemes.")
        ios_app = st.selectbox("Select iPhone App", [
            "- Select -",
            "Apple Music",
            "Apple Shortcuts"
        ], key="ios_select")
        
        if ios_app != "- Select -":
            app_choice = ios_app
            category_context = "iPhone"

    # --- Logic Handler ---
    if app_choice:
        st.divider()
        st.markdown(f"**Configure: {app_choice}**")
        
        # === Universal ===
        if app_choice == "Instagram":
            # Action Selection
            ig_action = st.radio("Action", ["Open Profile", "Open Camera"], horizontal=True)
            if ig_action == "Open Profile":
                username = st.text_input("Username", placeholder="instagram")
                if username: app_payload = f"instagram://user?username={username}"
            else:
                st.info("Opens the Stories Camera directly.")
                app_payload = "instagram://camera"

        elif app_choice == "Telegram":
            tg_action = st.radio("Action", ["Chat / User", "Join Group (Invite Link)"], horizontal=True)
            if tg_action == "Chat / User":
                username = st.text_input("Username", placeholder="telegram")
                if username: app_payload = f"tg://resolve?domain={username}"
            else:
                invite_hash = st.text_input("Invite Code (after t.me/joinret/)", placeholder="AAAAAF...")
                if invite_hash: app_payload = f"tg://join?invite={invite_hash}"

        elif app_choice == "Spotify":
            sp_type = st.selectbox("Type", ["Track", "Album", "Artist", "Playlist"])
            sp_id = st.text_input("ID", placeholder="4cOdK2wGLETKBW3PvgPWqT")
            if sp_id: app_payload = f"spotify:{sp_type.lower()}:{sp_id}"

        elif app_choice == "WhatsApp":
            wa_action = st.radio("Action", ["Message Contact", "Join Group"], horizontal=True)
            
            if wa_action == "Message Contact":
                st.caption("Start a chat (even with unsaved numbers).")
                wa_num = st.text_input("Phone Number (Intl Format, No +)", placeholder="15551234567")
                wa_text = st.text_input("Pre-filled Message (Optional)", placeholder="Hello!")
                
                # Construct wa.me URL (Universal Link)
                # Format: https://wa.me/<number>?text=<text>
                base_url = "https://wa.me/"
                
                if wa_num:
                    clean_num = wa_num.strip().replace('+', '').replace(' ', '').replace('-', '')
                    base_url += clean_num
                
                if wa_text:
                    # We rely on standard string handling; robustness could add quote_plus but minimal is fine here
                    if "?" not in base_url and wa_num: base_url += f"?text={wa_text}"
                    elif "?" not in base_url and not wa_num: base_url += f"?text={wa_text}" # wa.me/?text=...
                    else: base_url += f"&text={wa_text}" # specific edge cases, usually just ?text if no num
                
                # Simple validation: valid if at least one field exists
                if wa_num or wa_text:
                    app_payload = base_url
                    
            elif wa_action == "Join Group":
                wa_invite = st.text_input("Invite Link or Code", placeholder="GlYt123abc...")
                if wa_invite:
                    clean_invite = wa_invite.strip()
                    if "chat.whatsapp.com" in clean_invite:
                        app_payload = clean_invite # User pasted full URL
                    else:
                        app_payload = f"https://chat.whatsapp.com/{clean_invite}"

        elif app_choice == "TikTok":
            user_id = st.text_input("User ID (Numeric preferred)", placeholder="123456789")
            if user_id: app_payload = f"tiktok://user?user_id={user_id}"

        elif app_choice == "Twitter / X":
            username = st.text_input("Username", placeholder="x")
            if username: app_payload = f"twitter://user?screen_name={username}"

        elif app_choice == "Facebook":
            fb_id = st.text_input("Numeric Profile ID", placeholder="10000000000")
            if fb_id: app_payload = f"fb://profile/{fb_id}"

        elif app_choice == "Twitch":
            channel = st.text_input("Channel Name", placeholder="ninja")
            if channel: app_payload = f"twitch://stream/{channel}"

        elif app_choice == "Netflix":
            nf_id = st.text_input("Title ID", placeholder="80057281")
            if nf_id: app_payload = f"nflx://www.netflix.com/title/{nf_id}"

        # === Android ===
        elif app_choice == "Force App Launch (AAR)":
            pkg = st.text_input("Package Name", placeholder="com.spotify.music")
            if pkg: 
                app_payload = pkg
                app_type_code = 'aar' # Special handling

        elif app_choice == "YouTube (Native)":
            st.warning("Android Native Scheme (vnd.youtube).")
            yt_id = st.text_input("Video ID", placeholder="dQw4w9WgXcQ")
            if yt_id: app_payload = f"vnd.youtube://{yt_id}"

        elif app_choice == "Shazam":
            st.info("Starts Shazam listener.")
            app_payload = "shazam://recognize"

        # === iPhone ===
        elif app_choice == "Apple Music":
            am_id = st.text_input("Album ID", placeholder="123456789")
            if am_id: app_payload = f"music://music.apple.com/album/{am_id}"

        elif app_choice == "Apple Shortcuts":
            sc_name = st.text_input("Shortcut Name (Exact Match)", placeholder="MyShortcut")
            # Shortcuts scheme needs URL encoding for safety, we'll do basic replacement
            if sc_name: 
                safe_name = sc_name.replace(" ", "%20")
                app_payload = f"shortcuts://run-shortcut?name={safe_name}"

        # --- Add Button ---
        if st.button(f"Add {app_choice} Record"):
            if app_payload:
                record = {
                    'type': app_type_code,
                    'content': app_payload
                }
                if app_type_code == 'aar':
                     record['pkg'] = app_payload 
                
                st.session_state['records'].append(record)
                st.success(f"Added {app_choice} ({category_context})!")
                st.rerun()
            else:
                st.error("Please fill in the required fields.")

# --- Record List & Memory Usage ---
st.divider()
st.subheader("Current Records")

# Convert session records to ndef objects for calculation
ndef_objects = []
for r in st.session_state['records']:
    if r['type'] == 'text':
        ndef_objects.append(ndef.TextRecord(r['content'], r['lang']))
    elif r['type'] == 'uri':
        ndef_objects.append(ndef.UriRecord(r['content']))
    elif r['type'] == 'mime':
        ndef_objects.append(ndef.Record(r['mime_type'], data=r['content'].encode('utf-8')))
    elif r['type'] == 'wifi':
        ndef_objects.append(nfc_core.create_wifi_payload(r['ssid'], r['auth'], r['password']))
    elif r['type'] == 'aar':
        ndef_objects.append(ndef.Record('urn:nfc:ext:android.com:pkg', data=r['pkg'].encode('utf-8')))

# Calculate Size
try:
    if ndef_objects:
        # We need to simulate the message encoding to get size
        encoder = ndef.message_encoder(ndef_objects)
        payload = b''.join(encoder)
        payload_size = len(payload)
        tlv_size = payload_size + (4 if payload_size >= 255 else 2) # T + L field
        total_used = tlv_size + 1 # Terminator
    else:
        total_used = 1 # Terminator only
        
    max_mem = NtagSeries.MEMORY_SIZE[tag_type]
    actual_max_ndef = max_mem - 16 # Rough safety margin for header
    
    st.progress(min(total_used / actual_max_ndef, 1.0))
    st.caption(f"Used: {total_used} / {actual_max_ndef} bytes (available for NDEF)")
    
    if total_used > actual_max_ndef:
        st.error(f"❌ Storage Exceeded! Remove some records.")

except Exception as e:
    st.error(f"Error calculating size: {e}")

# List Items
for i, r in enumerate(st.session_state['records']):
    col1, col2 = st.columns([0.8, 0.2])
    with col1:
        if r['type'] == 'text':
            st.markdown(f"**Text ({r['lang']})**: {r['content']}")
        elif r['type'] == 'uri':
            st.markdown(f"**URI**: {r['content']}")
        elif r['type'] == 'wifi':
            st.markdown(f"**WiFi**: {r['ssid']} ({r['auth']})")
        elif r['type'] == 'aar':
            st.markdown(f"**Android App**: {r['pkg']}")
        elif r['type'] == 'mime':
            name = r.get('display_name', 'MIME Data')
            st.markdown(f"**{name}**")
            
    with col2:
        if st.button("❌", key=f"del_{i}"):
            st.session_state['records'].pop(i)
            st.rerun()

# --- Generation ---
st.divider()

generate_btn = st.button("💾 Generate & Download .bin File", type="primary", disabled=(len(ndef_objects) == 0), use_container_width=True)

if generate_btn:
    try:
        bin_data = nfc_core.generate_ntag_dump(tag_type, ndef_objects)
        
        final_filename = output_name.strip()
        if not final_filename.endswith(".bin"):
            final_filename += ".bin"
            
        st.success(f"Ready: {final_filename}")
        st.download_button(
            label="⬇️ Download Now",
            data=bytes(bin_data),
            file_name=final_filename,
            mime="application/octet-stream",
            use_container_width=True
        )
    except Exception as e:
        st.error(f"Generation Error: {e}")
