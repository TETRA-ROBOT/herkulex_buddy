## 설치 / Install
ROS 2 Jazzy (Ubuntu 24.04) 작업 공간에 받아서 빌드해요. / Build it in a ROS 2 Jazzy workspace:

```bash
mkdir -p ~/ros2_ws/src && cd ~/ros2_ws/src
git clone --branch <이 버전 / this tag> https://github.com/TETRA-ROBOT/herkulex_buddy.git
cd ~/ros2_ws && rosdep install --from-paths src --ignore-src -y && colcon build
source install/setup.bash
```

HOVIS 관제는 [HOVIS Studio](https://github.com/TETRA-ROBOT/hovis-studio/releases/latest) 의 🛰️ 관제 탭과 함께 써요.
