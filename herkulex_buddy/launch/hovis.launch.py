"""HOVIS Lite·Fighter 관제 시작하기: hovis_node + rosbridge(HOVIS Studio 연결) + 라이다 위치.

지도 그리기(slam_toolbox)와 길찾기(nav2)는 HOVIS Studio 나 서비스로 켤 때 hovis_node 가 켜요.

    ros2 launch herkulex_buddy hovis.launch.py                                   # 가상 로봇 + 가상 방
    ros2 launch herkulex_buddy hovis.launch.py robot:=lite port:=/dev/ttyUSB0    # 진짜 HOVIS Lite
    ros2 launch herkulex_buddy hovis.launch.py robot:=fighter port:=/dev/ttyUSB0 mapping:=true

진짜 로봇에서 지도를 그리려면 라이다 드라이버를 따로 켜서 /scan 을 내 주세요
(frame_id 는 laser). 라이다가 로봇 어디에 달렸는지는 laser_x, laser_z 로 알려줘요.
HOVIS Studio → 🛰️ 관제 탭 → 로봇 추가 → 주소에 이 컴퓨터 IP 와 9090 을 적어요.
"""

import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _nodes(context):
    share = get_package_share_directory('herkulex_buddy')
    robot = LaunchConfiguration('robot').perform(context)
    config = LaunchConfiguration('config').perform(context) or \
        os.path.join(share, 'config', f'hovis_{robot}.yaml')
    overrides = {'robot': robot, 'port': LaunchConfiguration('port').perform(context)}
    name = LaunchConfiguration('name').perform(context)
    if name:
        overrides['name'] = name
    hovis = Node(
        package='herkulex_buddy', executable='hovis_node', name='hovis_node',
        output='screen', emulate_tty=True, parameters=[config, overrides])
    laser = Node(
        package='tf2_ros', executable='static_transform_publisher', name='hovis_laser_tf',
        arguments=['--x', LaunchConfiguration('laser_x'), '--z', LaunchConfiguration('laser_z'),
                   '--frame-id', 'base_footprint', '--child-frame-id', 'laser'])
    # nav2 기본 설정은 base_link 를 써요. HOVIS 는 발바닥(base_footprint)과 같은 자리로 둬요.
    base = Node(
        package='tf2_ros', executable='static_transform_publisher', name='hovis_base_tf',
        arguments=['--frame-id', 'base_footprint', '--child-frame-id', 'base_link'])
    return [hovis, laser, base]


def _rosbridge(context):
    # rosbridge_server is looked up only when it is wanted, so rosbridge:=false runs without it
    if LaunchConfiguration('rosbridge').perform(context).lower() not in ('true', '1', 'yes'):
        return []
    try:
        share = get_package_share_directory('rosbridge_server')
    except PackageNotFoundError:
        print('[hovis.launch] rosbridge_server 가 없어요: sudo apt install ros-jazzy-rosbridge-server '
              '(HOVIS Studio 연결 없이 쓰려면 rosbridge:=false)')
        raise
    return [IncludeLaunchDescription(
        AnyLaunchDescriptionSource(os.path.join(share, 'launch', 'rosbridge_websocket_launch.xml')),
        launch_arguments={'port': LaunchConfiguration('rosbridge_port').perform(context)}.items())]


def generate_launch_description() -> LaunchDescription:
    args = [
        DeclareLaunchArgument('robot', default_value='lite', description='lite 또는 fighter'),
        DeclareLaunchArgument('port', default_value='sim', description="'sim' 또는 /dev/ttyUSB0"),
        DeclareLaunchArgument('name', default_value='', description='관제 화면에 보일 이름'),
        DeclareLaunchArgument('config', default_value='',
                              description='설정 파일 (비우면 config/hovis_<robot>.yaml)'),
        DeclareLaunchArgument('rosbridge', default_value='true',
                              description='HOVIS Studio 가 연결할 rosbridge 웹소켓을 켤까요?'),
        DeclareLaunchArgument('rosbridge_port', default_value='9090'),
        DeclareLaunchArgument('mapping', default_value='false',
                              description='켜자마자 지도 그리기를 시작할까요?'),
        DeclareLaunchArgument('laser_x', default_value='0.0', description='라이다 앞뒤 위치 (m)'),
        DeclareLaunchArgument('laser_z', default_value='0.35', description='라이다 높이 (m)'),
    ]
    rosbridge = OpaqueFunction(function=_rosbridge)
    start_mapping = ExecuteProcess(
        cmd=['bash', '-c', 'sleep 3 && ros2 service call /hovis/mapping std_srvs/srv/SetBool "{data: true}"'],
        condition=IfCondition(LaunchConfiguration('mapping')))
    return LaunchDescription(args + [OpaqueFunction(function=_nodes), rosbridge, start_mapping])
