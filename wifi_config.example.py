# Copy this file to wifi_config.py and replace the example values.
# Networks are tried in order. Only entries in this list are used.
WIFI_NETWORKS = (
    ("your-primary-ssid", "your-primary-password"),
    ("your-backup-ssid", "your-backup-password"),
)

# Optional: enable unrestricted remote Python execution over TLS-PSK.
# Generate a unique random key with `openssl rand -hex 32`, then replace the
# placeholder below with the 64 hexadecimal characters. Never commit the key.
# REMOTE_EXEC_PSK = bytes.fromhex("replace-with-64-hexadecimal-characters")
# REMOTE_EXEC_PORT = 8267