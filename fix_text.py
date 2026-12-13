import sys
import io

# Set UTF-8 for console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

file_path = r'dashboard\app.py'

# Read file
with open(file_path, 'rb') as f:
    raw = f.read()
    
# Decode as UTF-8 to get the corrupted text
text = raw.decode('utf-8')

# Count before
print('Mencari karakter rusak...')
print('- Fire emoji corrupt:', text.count('ÃƒÂ°Ã…Â¸Ã…â€™Ã‚Â²'))
print('- Em-dash corrupt (1):', text.count('ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å"'))
print('- Em-dash corrupt (2):', text.count('ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â '))
print('- Middot corrupt:', text.count('Ãƒâ€šÃ‚Â·'))
print('- Superscript corrupt:', text.count('Ãƒâ€šÃ‚Â²'))

# Apply fixes
text = text.replace('ÃƒÂ°Ã…Â¸Ã…â€™Ã‚Â²', '🔥')
text = text.replace('ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å"', '—')
text = text.replace('ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â ', '—')
text = text.replace('Ãƒâ€šÃ‚Â·', '·')
text = text.replace('Ãƒâ€šÃ‚Â²', '²')

# Write back
with open(file_path, 'w', encoding='utf-8', newline='\n') as f:
    f.write(text)

print('\nSelesai! File sudah diperbaiki.')