cmake_minimum_required(VERSION 3.8)
project(herkulex_buddy_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(builtin_interfaces REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/BuddyState.msg"
  "msg/BuddyStates.msg"
  "msg/Move.msg"
  "msg/WalkSetting.msg"
  "msg/HovisStatus.msg"
  "srv/SetColor.srv"
  "srv/SetStrong.srv"
  "srv/PlayMotion.srv"
  "srv/FindBuddies.srv"
  "srv/ChangeId.srv"
  "srv/HovisMotion.srv"
  "srv/SaveMap.srv"
  "srv/MapPose.srv"
  "srv/OpenMap.srv"
  "srv/WalkSteps.srv"
  "srv/SetWalk.srv"
  "srv/CalibrateServos.srv"
  DEPENDENCIES builtin_interfaces
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
