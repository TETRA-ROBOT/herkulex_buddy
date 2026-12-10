"""서보 친구들 시작하기.

    ros2 launch herkulex_buddy buddy.launch.py                    # 가상 서보
    ros2 launch herkulex_buddy buddy.launch.py port:=/dev/ttyUSB0 # 진짜 서보
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    default_config = os.path.join(
        get_package_share_directory('herkulex_buddy'), 'config', 'buddy.yaml')
    args = [
        DeclareLaunchArgument('config', default_value=default_config,
                              description='설정 파일 (config/buddy.yaml)'),
        DeclareLaunchArgument('port', default_value='sim',
                              description="'sim' 또는 /dev/ttyUSB0"),
        DeclareLaunchArgument('ids', default_value='auto', description="'auto' 또는 '1,2'"),
        DeclareLaunchArgument('lang', default_value='ko', description='ko 또는 en'),
    ]
    node = Node(
        package='herkulex_buddy',
        executable='buddy_node',
        name='buddy_node',
        output='screen',
        emulate_tty=True,
        parameters=[
            LaunchConfiguration('config'),
            {
                'port': LaunchConfiguration('port'),
                'ids': LaunchConfiguration('ids'),
                'lang': LaunchConfiguration('lang'),
            },
        ],
    )
    return LaunchDescription(args + [node])
