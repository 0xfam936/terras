v_count = 0
vt_count = 0

print("Scanning 3D model...")

with open('assets/models/home.obj', 'r') as f:
    for line in f:
        if line.startswith('v '):
            v_count += 1
        elif line.startswith('vt '):
            vt_count += 1

print(f"Vertices (3D points): {v_count}")
print(f"UVs (Texture points): {vt_count}")

if v_count == vt_count:
    print("SUCCESS! The math matches. Ursina will load this perfectly.")
else:
    print(f"ERROR: Mismatch detected. You are missing {v_count - vt_count} UVs.")
