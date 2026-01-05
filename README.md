# Waypoint Mission Controller for Nav2

A ROS2 node that provides keyboard-controlled waypoint mission execution with pause/resume capabilities for Nav2 navigation stack.

## 🎯 Features

- ✅ **Dual waypoint input methods**: RViz2 Waypoint Mode + 2D Nav Goal
- ✅ **Keyboard control**: Start, Stop, Resume, Cancel missions
- ✅ **Pause/Resume**: Stop robot mid-mission and resume to next waypoint
- ✅ **Mission progress tracking**: Real-time waypoint status
- ✅ **Auto-completion detection**: Shows "MISSION COMPLETED" when done
- ✅ **Waypoint visualization**: See all waypoints in RViz2

## 📋 Requirements

- ROS2 Humble
- Nav2 navigation stack
- Python 3.10+
- Running map server and localization (AMCL)

## 🚀 Quick Start

### 1. Setup Nav2 Stack

```bash
# Launch your Nav2 stack (map, localization, navigation)
ros2 launch your_robot_bringup navigation.launch.py
```

### 2. Run Waypoint Controller

```bash
cd ~/your_workspace/scripts
python3 waypoint_mission_controller.py
```

### 3. Add Waypoints in RViz2

**METHOD 1: Waypoint / Nav Through Poses Mode (Recommended)**
1. Click the **"Waypoint / Nav Through Poses Mode"** button in RViz2
2. Click on the map multiple times to place waypoints
3. You'll see markers labeled `wp_1`, `wp_2`, etc.
4. Press **'A'** in terminal to start mission

**METHOD 2: 2D Nav Goal (Alternative)**
1. Click the **"2D Nav Goal"** button (green arrow)
2. Click on map to add each waypoint individually
3. Repeat to add multiple waypoints
4. Press **'A'** in terminal to start mission

### 4. Control Mission

Once waypoints are added:
- Press **A** → Start mission
- Press **S** → Stop/Pause (robot stays at current location)
- Press **W** → Resume (continues to next waypoint)
- Press **D** → Cancel (stops robot & clears all waypoints)
- Press **Q** → Quit program

## 🎮 Keyboard Commands

| Key | Action | Description |
|-----|--------|-------------|
| **A** | START | Begin navigation through waypoints |
| **S** | STOP | Pause mission (robot stops at current location) |
| **W** | RESUME | Continue to next waypoint from where stopped |
| **D** | CANCEL | Stop robot and clear all waypoints |
| **Q** | QUIT | Exit the program |

## 📊 Mission Behavior

### Stop/Resume Logic

When you press **S** (Stop):
- Robot **immediately cancels** current navigation goal
- Mission enters **PAUSED** state
- Current waypoint index is **preserved**

When you press **W** (Resume):
- Robot navigates to the **next waypoint** from current location
- Does NOT return to interrupted waypoint
- Example: If stopped between waypoint 2 and 3, resume goes to waypoint 3

### Mission Completion

When the last waypoint is reached:
```
✅ MISSION COMPLETED
Successfully reached all X waypoints!
```

All waypoints are automatically cleared, ready for new mission.

## 🔧 Technical Details

### Subscribed Topics

| Topic | Type | Purpose |
|-------|------|---------|
| `/waypoints` | `visualization_msgs/MarkerArray` | RViz2 waypoint markers |
| `/goal_pose` | `geometry_msgs/PoseStamped` | 2D Nav Goal clicks |

### Action Clients

| Action | Type | Purpose |
|--------|------|---------|
| `/navigate_to_pose` | `nav2_msgs/NavigateToPose` | Send navigation goals |

### Architecture

```
RViz2 Waypoint Mode
    ↓
/waypoints (MarkerArray)
    ↓
Waypoint Controller
    ├─ Extract poses from markers
    ├─ Store in memory
    ├─ Wait for keyboard command
    └─ Send to Nav2 one-by-one
        ↓
    /navigate_to_pose action
        ↓
    Nav2 Navigation Stack
```

## 📝 Example Usage

### Scenario: Warehouse Patrol

```bash
# Terminal 1: Launch Nav2
ros2 launch turtlebot3_navigation2 navigation2.launch.py

# Terminal 2: Run controller
python3 waypoint_mission_controller.py

# In RViz2:
# 1. Click "Waypoint / Nav Through Poses Mode"
# 2. Click 5 locations: Loading dock → Aisle 1 → Aisle 2 → Office → Loading dock

# In Terminal 2:
A  # Start patrol

# Mid-mission: Emergency stop
S  # Robot stops immediately

# After clearing obstacle
W  # Resume patrol

# End of day
D  # Cancel patrol and go home
```

## 🐛 Troubleshooting

### Waypoints not being received

**Problem**: No messages appear when clicking in RViz2

**Solution**: 
```bash
# Check if topics are active
ros2 topic list | grep -E 'waypoints|goal_pose'

# Verify waypoint messages
ros2 topic echo /waypoints

# Test with 2D Nav Goal instead
# Click "2D Nav Goal" button in RViz2
```

### Nav2 action server not available

**Problem**: "❌ Nav2 action server not available!"

**Solution**:
```bash
# Check if Nav2 is running
ros2 node list | grep bt_navigator

# Verify action server
ros2 action list | grep navigate_to_pose

# Restart Nav2 stack
```

### Robot doesn't move

**Problem**: Goal accepted but robot doesn't move

**Solution**:
- Check if robot is localized (AMCL shows converged particles)
- Verify costmaps are updating
- Check for obstacles blocking path
- Ensure waypoints are on valid map areas (not in walls/obstacles)

### Waypoints cleared after mission

**Behavior**: This is **intentional**

**Explanation**: 
- Mission controller clears waypoints after completion
- Prevents accidental re-runs
- Add new waypoints for next mission

## 🔄 Differences from Nav2 Waypoint Follower

| Feature | Nav2 Waypoint Follower | This Controller |
|---------|------------------------|-----------------|
| Waypoint Storage | ❌ Stateless (RAM only) | ✅ Persistent during session |
| Pause/Resume | ❌ Not supported | ✅ Full support |
| Keyboard Control | ❌ No | ✅ Yes (A/S/W/D/Q) |
| RViz2 Integration | ⚠️ Direct action only | ✅ Dual method support |
| Mission Progress | ⚠️ Limited feedback | ✅ Detailed logging |
| Cancel Behavior | ⚠️ Clears everything | ✅ Separate stop vs cancel |

## 📚 Code Structure

```python
WaypointMissionController
├── __init__()              # Initialize node & subscriptions
├── waypoint_markers_callback()  # Handle RViz2 waypoint markers
├── goal_pose_callback()    # Handle 2D Nav Goal clicks
├── keyboard_loop()         # Process keyboard commands
├── start_mission()         # Begin waypoint navigation
├── navigate_to_next_waypoint()  # Send goal to Nav2
├── goal_response_callback()     # Handle goal acceptance
├── result_callback()       # Process navigation result
├── stop_mission()          # Pause at current location
├── resume_mission()        # Continue to next waypoint
└── cancel_mission()        # Stop & clear all waypoints
```

## 🚦 State Machine

```
IDLE (no waypoints)
    ↓ (Add waypoints in RViz2)
READY (waypoints added)
    ↓ (Press 'A')
ACTIVE (navigating)
    ↓ (Press 'S')        ↓ (Reach last waypoint)
PAUSED                   COMPLETED
    ↓ (Press 'W')            ↓
ACTIVE (resume)          IDLE (auto-clear)
    ↓ (Press 'D')
IDLE (canceled)
```

## 📄 License

This is a custom ROS2 navigation controller for educational and research purposes.

## 🤝 Contributing

For bug reports or feature requests, please provide:
- ROS2 version
- Nav2 version
- Console output with error messages
- Steps to reproduce issue

## 📞 Support

**Common issues:**
1. Waypoints not received → Verify topic connections
2. Nav2 not responding → Check navigation stack health
3. Robot stops unexpectedly → Review costmap obstacles

---

**Author**: Harshit Patro  
**Last Updated**: January 2026  
**Version**: 1.0.0
