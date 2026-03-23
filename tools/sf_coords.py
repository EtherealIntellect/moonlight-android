#!/usr/bin/env python3
"""
SurfaceFlinger coordinate transform simulator.
Predicts exactly how a buffer maps to the physical display
given panel dimensions, app rotation, parent transforms, and child layer config.
"""

import sys

def simulate(
    # Physical panel (portrait native)
    panel_w=720, panel_h=1600,
    # App rotation (0=portrait, 1=landscape CCW, 2=upside-down, 3=landscape CW)
    rotation=1,
    # Parent SurfaceView bounds in app coords (landscape: width x height)
    sv_w=1280, sv_h=720,
    # Letterbox offsets in physical portrait coords
    letterbox_top=181, letterbox_bottom=None,  # None = symmetric
    letterbox_left=0, letterbox_right=None,
    # Child buffer dimensions
    buf_w=1280, buf_h=720,
    # Child SurfaceControl position relative to parent (in parent coords)
    child_x=0, child_y=0,
    # Buffer transform on child (0=none, 1=FLIP_H, 2=FLIP_V, 4=ROT_90, etc)
    buf_transform=0,
):
    print(f"=== SurfaceFlinger Coordinate Simulation ===")
    print(f"Panel: {panel_w}x{panel_h} (portrait native)")
    print(f"Rotation: {rotation} ({'portrait' if rotation==0 else 'landscape CCW' if rotation==1 else 'landscape CW' if rotation==3 else 'other'})")
    print(f"SurfaceView (app coords): {sv_w}x{sv_h}")
    print(f"Child buffer: {buf_w}x{buf_h}")
    print(f"Buffer transform: {buf_transform:#x}")
    print()

    # Step 1: Physical display area for the SurfaceView (in portrait coords)
    if letterbox_bottom is None:
        letterbox_bottom = letterbox_top
    if letterbox_right is None:
        letterbox_right = letterbox_left

    if rotation == 1 or rotation == 3:
        # Landscape: SV maps to portrait coords with letterboxing
        # Portrait physical: x=[letterbox_left..panel_w-letterbox_right], y=[letterbox_top..panel_h-letterbox_bottom]
        phys_left = letterbox_left
        phys_top = letterbox_top
        phys_right = panel_w - letterbox_right
        phys_bottom = panel_h - letterbox_bottom
    else:
        phys_left = letterbox_left
        phys_top = letterbox_top
        phys_right = panel_w - letterbox_right
        phys_bottom = panel_h - letterbox_bottom

    phys_w = phys_right - phys_left
    phys_h = phys_bottom - phys_top
    print(f"Physical display area (portrait coords): [{phys_left}, {phys_top}, {phys_right}, {phys_bottom}]")
    print(f"Physical display area size: {phys_w}x{phys_h}")
    print()

    # Step 2: Scale factor from app coords to physical coords
    if rotation == 1 or rotation == 3:
        # In landscape, app width maps to physical height, app height maps to physical width
        scale_x = phys_h / sv_w  # app X -> physical Y extent
        scale_y = phys_w / sv_h  # app Y -> physical X extent
    else:
        scale_x = phys_w / sv_w
        scale_y = phys_h / sv_h

    print(f"Parent scale: x={scale_x:.4f}, y={scale_y:.4f}")
    if abs(scale_x - 1.0) > 0.001 or abs(scale_y - 1.0) > 0.001:
        print(f"*** SCALE detected! HWC will likely fall back to CLIENT composition ***")
        print(f"    To avoid: need buffer dimensions that map 1:1 to physical pixels")
    print()

    # Step 3: Child buffer in display coords
    # After rotation, the buffer dimensions in physical coords are:
    if buf_transform & 4:  # ROT_90 or ROT_270
        display_buf_w = buf_h
        display_buf_h = buf_w
    else:
        display_buf_w = buf_w
        display_buf_h = buf_h

    # After parent rotation (landscape), buffer further transforms
    if rotation == 1:
        # ROT_90 from SF perspective
        final_buf_w = display_buf_h  # physical X = buf Y
        final_buf_h = display_buf_w  # physical Y = buf X
        parent_transform = "ROT_90"
    elif rotation == 3:
        final_buf_w = display_buf_h
        final_buf_h = display_buf_w
        parent_transform = "ROT_270"
    else:
        final_buf_w = display_buf_w
        final_buf_h = display_buf_h
        parent_transform = "IDENTITY"

    print(f"Buffer after own transform: {display_buf_w}x{display_buf_h}")
    print(f"Buffer after parent rotation ({parent_transform}): {final_buf_w}x{final_buf_h}")
    print()

    # Step 4: displayFrame (where on physical screen)
    df_left = phys_left + int(child_x * scale_y)  # child position scaled
    df_top = phys_top + int(child_y * scale_x)
    df_right = df_left + int(final_buf_w * scale_y)
    df_bottom = df_top + int(final_buf_h * scale_x)

    # Clip to physical area
    df_left = max(df_left, phys_left)
    df_top = max(df_top, phys_top)
    df_right = min(df_right, phys_right)
    df_bottom = min(df_bottom, phys_bottom)

    print(f"displayFrame (portrait coords): [{df_left}, {df_top}, {df_right}, {df_bottom}]")
    print(f"displayFrame size: {df_right - df_left}x{df_bottom - df_top}")
    print()

    # Step 5: Check if DEVICE composition is likely
    needs_scale = (df_right - df_left != final_buf_w) or (df_bottom - df_top != final_buf_h)
    combined_transform = buf_transform
    if rotation == 1:
        combined_transform |= 4  # ROT_90
    elif rotation == 3:
        combined_transform |= 4 | 2  # ROT_270 = ROT_90 + FLIP_V effectively

    print(f"=== HWC Prediction ===")
    print(f"Combined transform: {combined_transform:#x}")
    print(f"Needs scaling: {needs_scale}")
    if needs_scale:
        print(f"  Scale X: {(df_right-df_left)/final_buf_w:.4f}")
        print(f"  Scale Y: {(df_bottom-df_top)/final_buf_h:.4f}")

    will_be_device = not needs_scale and combined_transform in (0, 4, 2, 6, 1, 5, 3, 7)
    print(f"Likely composition: {'DEVICE' if will_be_device else 'CLIENT'}")
    print()

    # Step 6: What buffer size WOULD give DEVICE composition?
    if needs_scale and (rotation == 1 or rotation == 3):
        ideal_w = phys_h  # app X -> physical height direction
        ideal_h = phys_w  # app Y -> physical width direction
        print(f"=== For DEVICE composition ===")
        print(f"Buffer should be: {ideal_w}x{ideal_h}")
        print(f"After ROT_90 in physical coords: {ideal_h}x{ideal_w}")
        print(f"This maps 1:1 to physical area {phys_w}x{phys_h}")
        print(f"Video is {sv_w}x{sv_h}, so content would be {'stretched' if ideal_w != sv_w or ideal_h != sv_h else 'exact fit'}")

    return {
        'displayFrame': (df_left, df_top, df_right, df_bottom),
        'scale': (scale_x, scale_y),
        'needs_scale': needs_scale,
        'will_be_device': will_be_device,
        'ideal_buf': (phys_h, phys_w) if (rotation == 1 or rotation == 3) else (phys_w, phys_h),
    }


if __name__ == '__main__':
    print("=" * 60)
    print("SCENARIO 1: Current state (1280x720 buffer, landscape)")
    print("=" * 60)
    simulate(
        panel_w=720, panel_h=1600,
        rotation=1,
        sv_w=1280, sv_h=720,
        letterbox_top=181, letterbox_bottom=1600-1461,  # from dumpsys: [0 181 720 1461]
        buf_w=1280, buf_h=720,
    )

    print("\n" + "=" * 60)
    print("SCENARIO 2: Buffer matching physical area")
    print("=" * 60)
    result = simulate(
        panel_w=720, panel_h=1600,
        rotation=1,
        sv_w=1280, sv_h=720,
        letterbox_top=181, letterbox_bottom=1600-1461,
        buf_w=1280, buf_h=720,  # will be recalculated
    )
    # Now simulate with ideal buffer
    ideal = result['ideal_buf']
    print(f"\n--- Re-running with ideal buffer {ideal[0]}x{ideal[1]} ---\n")
    simulate(
        panel_w=720, panel_h=1600,
        rotation=1,
        sv_w=1280, sv_h=720,
        letterbox_top=181, letterbox_bottom=1600-1461,
        buf_w=ideal[0], buf_h=ideal[1],
    )

    print("\n" + "=" * 60)
    print("SCENARIO 3: What if we DON'T use a child SC and just render to the SurfaceView?")
    print("=" * 60)
    print("(Normal path - SurfaceView handles all transforms internally)")
    print("The SurfaceView's own layer gets DEVICE because SF handles its rotation")
    print("natively without needing a buffer transform on the layer.")
    print("This is why com.limelight.perf.custom/...Game always shows DEVICE.")
