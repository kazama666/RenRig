# Ren Rig - Blender Human Character Rigging Tool

Ren Rig is a powerful Blender add-on designed to create professional human character rigs with advanced animation controls. Perfect for animators, game developers, and 3D artists who need high-quality character rigs for their projects.

## Features

- **Complete Human Body Rig**: Full-body character rig with arms, legs, torso, fingers and toes support
- **IK/FK System**: Seamless inverse kinematics and forward kinematics switching
- **Advanced Controls**: Customizable parameters for enhanced animation control
- **Visual Layer Management**: Toggle visibility of different bone layers
- **Muscle System**: Optional muscle simulation for more realistic movement
- **Collision Detection**: Self-collision support to prevent geometry intersection
- **Real-time Animation Support**: Frame-rate controlled real-time updates

## Installation

1. Download the Ren Rig add-on package
2. Open Blender and go to `Edit` → `Preferences` → `Add-ons`
3. Click `Install` and select the Ren Rig zip file
4. Enable the add-on by checking the checkbox next to "Ren Rig"
5. The "Ren Rig" panel will appear in the 3D View's Item tab

## Quick Start

### Creating a New Rig

1. Switch to Object Mode in Blender
2. In the 3D Viewport, go to the Item tab (right side panel)
3. Find the "Ren Rig" panel
4. If viewing an existing rig, you'll see rig controls; for empty scene, you'll see build options
5. Configure your rig settings:
   - Choose your rig name
   - Select basic options: fingers, toes, twist bone segments
   - Add extra components: elbows, hips, kneels, groins
   - Choose muscle systems: shoulders, chest, back, etc.
   - Enable collision areas: kneels, elbows, armpits
6. Click "Build Rig" to create your character rig

### Using Pre-built Characters

Alternatively, you can add pre-made character examples:
1. Go to `Add` → `Armature` → `Ren Rig`
2. Choose from "Female" or "Ren (Rig Example)" templates

### Working with Your Rig

Once your rig is created, you'll see control options in the panel:

#### Layer Visibility
Control which parts of your rig are visible:
- Torso layer
- Arm layers (Left and Right)
- Finger layer (if included)
- Leg layers (Left and Right) 
- Toe layer (if included)
- Root bones
- Deformation bones

#### Animation Controls
- **IK/FK Matching**: Switch between IK and FK poses seamlessly
- **Hand Parenting**: Control hand positioning relative to different body parts (pivot, chest, waist, hips, head)
- **Parameter Sliders**: Fine-tune various rigging parameters
- **Keyframing**: Set keyframes for all rig parameters and IK/FK blending

## Main Animation Techniques

### IK/FK Blending
1. Select the FK hand or foot bone in Pose Mode
2. Adjust the "ikfk" slider to blend between IK and FK positions
3. Use the "Match FK/IK" button to align poses between the systems
4. Keyframe the blend parameter for smooth transitions

### Hand Positioning
1. Select an IK arm bone
2. Use the "Hand Parent" dropdown to change how the hand follows body movements
3. Options include pivot, chest, waist, hips, and head as reference points
4. Animate these changes over time as needed

### Muscle Controls
If you enabled muscle systems during rig creation:
1. Access muscle parameters through the bone properties
2. Adjust muscle bulge and interaction parameters
3. Keyframe these values for realistic muscle movement during animation

## Best Practices

- Start with simple rigs (basic options only) when learning
- Use twist bones (2-3 segments) for more realistic limb bending
- Consider your animation needs when choosing which extra components to include
- Save your work frequently, especially before rebuilding rigs
- Test animations early to ensure the rig meets your project needs

## Troubleshooting

- **No Rig Panel Visible**: Ensure you have selected an armature object
- **Rig Not Responding**: Switch to Pose Mode to access animation controls
- **Unusual Movement**: Check bone parenting and constraints in Pose Mode
- **Performance Issues**: Reduce twist bone segments or disable muscle systems if real-time playback is slow

## Compatibility

- Blender 4.2.0 and above
- Works on Windows, macOS, and Linux
- Compatible with standard Blender animation workflows

---

*Created by Kazama666*  
*Version 0.5.0*