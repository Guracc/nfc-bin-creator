import struct
import ndef

class NtagSeries:
    NTAG213 = "NTAG213"
    NTAG215 = "NTAG215"
    NTAG216 = "NTAG216"

    # Total User Memory (Bytes)
    MEMORY_SIZE = {
        NTAG213: 144,
        NTAG215: 504,
        NTAG216: 888
    }

    # Helper to get capability container (CC)
    @staticmethod
    def get_cc(tag_type):
        if tag_type == NtagSeries.NTAG213:
            # E1 10 12 00 (12h = 18 * 8 = 144 bytes)
            return b'\xE1\x10\x12\x00'
        elif tag_type == NtagSeries.NTAG215:
            # E1 10 3E 00 (3Eh = 62 * 8 = 496 bytes -> actually 504 but CC maps usually 496 or 504 depending on formatting transparency)
            # Standard NTAG215 CC is often 3E for 504 bytes available
            return b'\xE1\x10\x3E\x00'
        elif tag_type == NtagSeries.NTAG216:
            # E1 10 6D 00 (6Dh = 109 * 8 = 872 bytes)
            return b'\xE1\x10\x6D\x00'
        return b'\x00\x00\x00\x00'

def generate_ntag_dump(tag_type, ndef_records):
    """
    Generates a full binary dump for the specified NTAG type containing the NDEF message.
    
    Args:
        tag_type (str): one of NtagSeries constants.
        ndef_records (list): List of ndef.Record objects.
        
    Returns:
        bytearray: The complete binary dump.
    Raises:
        ValueError: If payload is too large for the tag.
    """
    total_mem = NtagSeries.MEMORY_SIZE.get(tag_type, 504)
    data = bytearray(total_mem + 64) # Buffer a bit more just in case, but we stick to user mem + overhead
    
    # 1. Header (UID + BCC)
    # Generic fixed UID for emulation stability
    uid = [0x04, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66]
    
    # Page 0: 04 + UID0-2 + BCC0
    bcc0 = 0x88 ^ uid[0] ^ uid[1] ^ uid[2]
    data[0:4] = struct.pack("4B", uid[0], uid[1], uid[2], bcc0)
    
    # Page 1: UID3-6
    data[4:8] = struct.pack("4B", uid[3], uid[4], uid[5], uid[6])
    
    # Page 2: BCC1 + Internal + Lock (unlocked)
    bcc1 = uid[3] ^ uid[4] ^ uid[5] ^ uid[6]
    data[8:12] = struct.pack("4B", bcc1, 0x48, 0x00, 0x00)
    
    # 2. Capability Container (CC) - Page 3
    data[12:16] = NtagSeries.get_cc(tag_type)
    
    # 3. NDEF Message Encoding
    encoder = ndef.message_encoder(ndef_records)
    message_bytes = b''.join(encoder)
    
    # 4. TLV Wrapper
    # T=03 (NDEF Message), L=Length, V=Value
    tlv_len_header = b''
    if len(message_bytes) < 255:
        tlv_len_header = b'\x03' + struct.pack("B", len(message_bytes))
    else:
        tlv_len_header = b'\x03\xFF' + struct.pack(">H", len(message_bytes))
        
    full_payload = tlv_len_header + message_bytes + b'\xFE' # Terminator
    
    # Check size
    # Allow simple NDEF area calculation: Total - 16 bytes header
    max_ndef_area = total_mem - 16
    if len(full_payload) > max_ndef_area:
        raise ValueError(f"Payload too large! {len(full_payload)} bytes > {max_ndef_area} bytes available.")
        
    # Copy to data
    data[16 : 16 + len(full_payload)] = full_payload
    
    # Trim to exact size if we want a precise file size, or keep standard dump size
    # Typically 540 bytes for NTAG215 is standard dump size even if user mem is 504
    final_size = total_mem + 36 # rough overhead buffer or standard dump size
    # Let's return standard expected dump sizes
    if tag_type == NtagSeries.NTAG213: final_size = 180  # 45 pages * 4
    if tag_type == NtagSeries.NTAG215: final_size = 540  # 135 pages * 4
    if tag_type == NtagSeries.NTAG216: final_size = 924  # 231 pages * 4
    
    return data[:final_size]

def create_wifi_payload(ssid, auth_type, password):
    """
    Manually constructs a WiFi Simple Config (WSC) payload.
    This avoids ndeflib issues and ensures correct byte structure.
    
    Structure:
    - Credential (0x100E)
        - Network Index (0x1026) : 0x01
        - SSID (0x1045) : SSID bytes
        - Auth Type (0x1003) : 2 bytes (Open=1, WPA=2, WPA2=32)
        - Enc Type (0x100F) : 2 bytes (None=1, TKIP=4, AES=8)
        - Network Key (0x1027) : Password bytes
    """
    
    # 1. Component TLVs
    # Network Index (1 byte)
    idx_tlv = b'\x10\x26\x00\x01\x01'
    
    # SSID
    ssid_bytes = ssid.encode('utf-8')
    ssid_tlv = b'\x10\x45' + struct.pack(">H", len(ssid_bytes)) + ssid_bytes
    
    # Auth Type
    # Map: Open -> 0x01, WPA -> 0x02, WPA2 -> 0x20
    auth_val = 0x0001
    if auth_type == "WPA": auth_val = 0x0002
    elif auth_type == "WPA2": auth_val = 0x0020
    auth_tlv = b'\x10\x03\x00\x02' + struct.pack(">H", auth_val)
    
    # Encryption Type
    # Map: None -> 0x01, TKIP -> 0x04, AES -> 0x08
    # Simplified logic: If Open -> None, Else -> AES (Most common)
    enc_val = 0x0001
    if auth_type != "Open": enc_val = 0x0008
    enc_tlv = b'\x10\x0F\x00\x02' + struct.pack(">H", enc_val)
    
    # Network Key
    key_tlv = b''
    if auth_type != "Open" and password:
        pass_bytes = password.encode('utf-8')
        key_tlv = b'\x10\x27' + struct.pack(">H", len(pass_bytes)) + pass_bytes
        
    # 2. Assemble Credential
    credential_body = idx_tlv + ssid_tlv + auth_tlv + enc_tlv + key_tlv
    credential_tlv = b'\x10\x0E' + struct.pack(">H", len(credential_body)) + credential_body
    
    # 3. Create MIME Record for application/vnd.wfa.wsc
    # Wifi Config is technically a MIME record with that type using the WSC binary as payload
    record = ndef.Record('application/vnd.wfa.wsc', data=credential_tlv)
    return record
