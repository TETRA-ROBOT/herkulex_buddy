cmake_minimum_required(VERSION 3.8)
project(herkulex_buddy_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/BuddyState.msg"
  "msg/BuddyStates.msg"
  "msg/Move.msg"
  "srv/SetColor.srv"
  "srv/SetStrong.srv"
  "srv/PlayMotion.srv"
  "srv/FindBuddies.srv"
  "srv/ChangeId.srv"
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
