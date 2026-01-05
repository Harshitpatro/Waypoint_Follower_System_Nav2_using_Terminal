#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from nav2_msgs.action import NavigateToPose
from geometry_msgs.msg import PoseStamped
from visualization_msgs.msg import MarkerArray
from action_msgs.msg import GoalStatus
import threading
import sys
import select

class WaypointMissionController(Node):
    def __init__(self):
        super().__init__('waypoint_mission_controller')
        
        # Action client for Nav2
        self.nav_client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        
        # Subscribe to /waypoints (MarkerArray from RViz2 Waypoint Mode)
        self.waypoint_markers_sub = self.create_subscription(
            MarkerArray,
            '/waypoints',
            self.waypoint_markers_callback,
            10
        )
        
        # Also subscribe to /goal_pose for manual 2D Nav Goal
        self.goal_pose_sub = self.create_subscription(
            PoseStamped,
            '/goal_pose',
            self.goal_pose_callback,
            10
        )
        
        # Mission state
        self.waypoints = []
        self.current_waypoint_idx = 0
        self.mission_active = False
        self.mission_paused = False
        self.current_goal_handle = None
        self.last_marker_count = 0
        
        self.get_logger().info("="*70)
        self.get_logger().info("     Waypoint Mission Controller - RViz2 Integration")
        self.get_logger().info("="*70)
        self.get_logger().info("")
        self.get_logger().info("📡 Subscribed to:")
        self.get_logger().info("   ✓ /waypoints (MarkerArray)")
        self.get_logger().info("   ✓ /goal_pose (PoseStamped)")
        self.get_logger().info("")
        self.get_logger().info("="*70)
        self.get_logger().info("HOW TO ADD WAYPOINTS:")
        self.get_logger().info("="*70)
        self.get_logger().info("")
       
        self.get_logger().info("")
        self.get_logger().info("="*70)
        self.get_logger().info("🎮 KEYBOARD CONTROLS:")
        self.get_logger().info("="*70)
        self.get_logger().info("  A = START mission (begin navigation)")
        self.get_logger().info("  S = STOP (pause at current location)")
        self.get_logger().info("  W = RESUME (continue to next waypoint)")
        self.get_logger().info("  D = CANCEL (stop robot & clear all waypoints)")
        self.get_logger().info("  Q = QUIT program")
        self.get_logger().info("")
        self.get_logger().info("="*70)
        self.get_logger().info("⏳ Ready! Add waypoints in RViz2 now...")
        self.get_logger().info("="*70)
        self.get_logger().info("")
        
        # Keyboard input thread
        self.input_thread = threading.Thread(target=self.keyboard_loop, daemon=True)
        self.input_thread.start()

    def waypoint_markers_callback(self, msg: MarkerArray):
        """Extract waypoints from RViz2 MarkerArray visualization"""
        if self.mission_active and not self.mission_paused:
            return
        
        # Extract actual waypoint markers (type 0 = ARROW)
        waypoint_markers = [m for m in msg.markers if m.type == 0 and m.action == 0]
        
        # Only update if we have new waypoints
        if len(waypoint_markers) > self.last_marker_count:
            self.last_marker_count = len(waypoint_markers)
            
            # Clear and rebuild waypoint list
            self.waypoints.clear()
            
            for marker in waypoint_markers:
                # Convert marker pose to PoseStamped
                pose = PoseStamped()
                pose.header = marker.header
                pose.pose = marker.pose
                self.waypoints.append(pose)
            
            self.get_logger().info("")
            self.get_logger().info("─"*70)
            self.get_logger().info(f"✅ WAYPOINTS UPDATED: {len(self.waypoints)} total")
            self.get_logger().info("─"*70)
            for i, wp in enumerate(self.waypoints, 1):
                self.get_logger().info(f"   Waypoint {i}: x={wp.pose.position.x:.2f}m, y={wp.pose.position.y:.2f}m")
            self.get_logger().info("─"*70)
            self.get_logger().info("📊 Ready to start! Press 'A' when done adding waypoints")
            self.get_logger().info("")
        
        # Handle waypoint deletion (when markers are removed)
        elif len(waypoint_markers) < self.last_marker_count:
            self.last_marker_count = len(waypoint_markers)
            if len(waypoint_markers) == 0:
                self.waypoints.clear()
                self.get_logger().info("🗑️  All waypoints cleared")

    def goal_pose_callback(self, msg: PoseStamped):
        """Handle /goal_pose from RViz2 '2D Nav Goal' button"""
        if self.mission_active and not self.mission_paused:
            self.get_logger().warn("⚠ Mission running! Press 'S' to stop first")
            return
        
        if msg.header.frame_id == '':
            msg.header.frame_id = 'map'
        
        self.waypoints.append(msg)
        
        self.get_logger().info("")
        self.get_logger().info("─"*70)
        self.get_logger().info(f"✅ WAYPOINT {len(self.waypoints)} ADDED (via 2D Nav Goal)")
        self.get_logger().info(f"   Position: x={msg.pose.position.x:.2f}m, y={msg.pose.position.y:.2f}m")
        self.get_logger().info("─"*70)
        self.get_logger().info(f"📊 Total waypoints: {len(self.waypoints)}")
        self.get_logger().info("   Press 'A' to start mission")
        self.get_logger().info("")

    def keyboard_loop(self):
        """Keyboard input handler"""
        while rclpy.ok():
            try:
                if sys.stdin in select.select([sys.stdin], [], [], 0.1)[0]:
                    cmd = sys.stdin.readline().strip().upper()
                    
                    if cmd == 'A':
                        self.start_mission()
                    elif cmd == 'S':
                        self.stop_mission()
                    elif cmd == 'W':
                        self.resume_mission()
                    elif cmd == 'D':
                        self.cancel_mission()
                    elif cmd == 'Q':
                        self.get_logger().info("Shutting down...")
                        rclpy.shutdown()
                    elif cmd != '':
                        self.get_logger().warn(f"❌ Unknown: {cmd}")
                        self.get_logger().info("Commands: A(start) S(stop) W(resume) D(cancel) Q(quit)")
            except:
                pass

    def start_mission(self):
        """Start mission execution"""
        if not self.waypoints:
            self.get_logger().warn("")
            self.get_logger().warn("="*70)
            self.get_logger().warn("⚠ NO WAYPOINTS!")
            self.get_logger().warn("="*70)
            self.get_logger().warn("Add waypoints in RViz2:")
            self.get_logger().warn("  • Use 'Waypoint / Nav Through Poses Mode'")
            self.get_logger().warn("  • OR use '2D Nav Goal' button")
            self.get_logger().warn("="*70)
            self.get_logger().warn("")
            return
        
        if self.mission_active and not self.mission_paused:
            self.get_logger().warn("Mission already running!")
            return
        
        self.mission_active = True
        self.mission_paused = False
        self.current_waypoint_idx = 0
        
        self.get_logger().info("")
        self.get_logger().info("="*70)
        self.get_logger().info(f"🚀 MISSION STARTED - {len(self.waypoints)} waypoints")
        self.get_logger().info("="*70)
        
        self.navigate_to_next_waypoint()

    def navigate_to_next_waypoint(self):
        """Navigate to next waypoint"""
        if not self.mission_active or self.mission_paused:
            return
        
        if self.current_waypoint_idx >= len(self.waypoints):
            self.get_logger().info("")
            self.get_logger().info("="*70)
            self.get_logger().info("✅ MISSION COMPLETED")
            self.get_logger().info("="*70)
            self.get_logger().info(f"Successfully reached all {len(self.waypoints)} waypoints!")
            self.get_logger().info("="*70)
            self.get_logger().info("")
            
            self.mission_active = False
            self.current_waypoint_idx = 0
            self.waypoints.clear()
            self.last_marker_count = 0
            return
        
        target = self.waypoints[self.current_waypoint_idx]
        target.header.stamp = self.get_clock().now().to_msg()
        
        if target.header.frame_id == '':
            target.header.frame_id = 'map'
        
        goal = NavigateToPose.Goal()
        goal.pose = target
        
        self.get_logger().info("")
        self.get_logger().info("─"*70)
        self.get_logger().info(f"🎯 NAVIGATING TO WAYPOINT {self.current_waypoint_idx + 1}/{len(self.waypoints)}")
        self.get_logger().info(f"   Target: x={target.pose.position.x:.2f}m, y={target.pose.position.y:.2f}m")
        self.get_logger().info("─"*70)
        
        if not self.nav_client.wait_for_server(timeout_sec=5.0):
            self.get_logger().error("❌ Nav2 action server not available!")
            return
        
        future = self.nav_client.send_goal_async(goal)
        future.add_done_callback(self.goal_response_callback)

    def goal_response_callback(self, future):
        """Handle goal acceptance"""
        handle = future.result()
        if not handle.accepted:
            self.get_logger().error("❌ Goal rejected by Nav2")
            return
        
        self.current_goal_handle = handle
        self.get_logger().info("✓ Goal accepted - Robot moving...")
        
        result_future = handle.get_result_async()
        result_future.add_done_callback(self.result_callback)

    def result_callback(self, future):
        """Handle navigation result"""
        result = future.result()
        
        if result.status == GoalStatus.STATUS_SUCCEEDED:
            self.get_logger().info("")
            self.get_logger().info("─"*70)
            self.get_logger().info(f"✅ REACHED WAYPOINT {self.current_waypoint_idx + 1}/{len(self.waypoints)}")
            self.get_logger().info("─"*70)
            
            if self.mission_active and not self.mission_paused:
                self.current_waypoint_idx += 1
                self.navigate_to_next_waypoint()
        elif result.status == GoalStatus.STATUS_CANCELED:
            self.get_logger().info(f"⏸ Waypoint {self.current_waypoint_idx + 1} canceled")
        else:
            self.get_logger().warn(f"⚠ Navigation failed: status={result.status}")

    def stop_mission(self):
        """Stop/pause mission"""
        if not self.mission_active:
            self.get_logger().warn("")
            self.get_logger().warn("⚠ No mission running!")
            self.get_logger().warn("")
            return
        
        if self.mission_paused:
            self.get_logger().warn("Already paused!")
            return
        
        self.mission_paused = True
        
        if self.current_goal_handle:
            self.current_goal_handle.cancel_goal_async()
        
        self.get_logger().info("")
        self.get_logger().info("="*70)
        self.get_logger().info("⏸ MISSION STOPPED (PAUSED)")
        self.get_logger().info("="*70)
        self.get_logger().info(f"🤖 Robot stopped before waypoint {self.current_waypoint_idx + 1}/{len(self.waypoints)}")
        self.get_logger().info("")
        self.get_logger().info("Next:")
        self.get_logger().info("  • Press 'W' to RESUME → Go to next waypoint")
        self.get_logger().info("  • Press 'D' to CANCEL → Clear all waypoints")
        self.get_logger().info("="*70)
        self.get_logger().info("")

    def resume_mission(self):
        """Resume paused mission"""
        if not self.mission_active:
            self.get_logger().warn("")
            self.get_logger().warn("⚠ No mission to resume!")
            self.get_logger().warn("")
            return
        
        if not self.mission_paused:
            self.get_logger().warn("Not paused!")
            return
        
        self.mission_paused = False
        
        self.get_logger().info("")
        self.get_logger().info("="*70)
        self.get_logger().info("▶️ MISSION RESUMED")
        self.get_logger().info("="*70)
        self.get_logger().info(f"Continuing to waypoint {self.current_waypoint_idx + 1}/{len(self.waypoints)}")
        self.get_logger().info("="*70)
        self.get_logger().info("")
        
        self.navigate_to_next_waypoint()

    def cancel_mission(self):
        """Cancel entire mission"""
        if not self.mission_active:
            self.get_logger().warn("")
            self.get_logger().warn("⚠ No mission to cancel!")
            self.get_logger().warn("")
            return
        
        if self.current_goal_handle:
            self.current_goal_handle.cancel_goal_async()
        
        count = len(self.waypoints)
        
        self.mission_active = False
        self.mission_paused = False
        self.current_waypoint_idx = 0
        self.waypoints.clear()
        self.last_marker_count = 0
        
        self.get_logger().info("")
        self.get_logger().info("="*70)
        self.get_logger().info("🛑 MISSION CANCELLED")
        self.get_logger().info("="*70)
        self.get_logger().info(f"🤖 Robot stopped at current location")
        self.get_logger().info(f"🗑️ Cleared {count} waypoints")
        self.get_logger().info("="*70)
        self.get_logger().info("")

def main():
    rclpy.init()
    controller = WaypointMissionController()
    
    try:
        rclpy.spin(controller)
    except KeyboardInterrupt:
        controller.get_logger().info("Shutting down...")
    finally:
        controller.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()