"""시몬 가라사대: /buddy/say 토픽으로 명령을 차례로 보내는 가장 쉬운 ROS2 노드.

    ros2 run herkulex_buddy simon_says

이 파일을 복사해서 commands 목록만 바꾸면 나만의 공연을 만들 수 있어요!
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

# (보낼 말, 다음 말까지 기다릴 초)
COMMANDS = [
    ('색 빨강', 0.5),
    ('move 1 60', 1.5),
    ('move 1 -60', 1.5),
    ('색 초록', 0.5),
    ('인사', 3.0),
    ('춤', 5.0),
    ('가운데', 1.5),
    ('무지개', 3.0),
]


class SimonSays(Node):
    def __init__(self) -> None:
        super().__init__('simon_says')
        self.publisher = self.create_publisher(String, 'buddy/say', 10)
        self.step = 0
        self.timer = self.create_timer(1.0, self.next_command)  # 1초 뒤 시작

    def next_command(self) -> None:
        self.timer.cancel()
        if self.step >= len(COMMANDS):
            self.get_logger().info('🎉 공연 끝!')
            raise SystemExit
        text, wait = COMMANDS[self.step]
        self.get_logger().info(f'🗣️  시몬 가라사대: "{text}"')
        self.publisher.publish(String(data=text))
        self.step += 1
        self.timer = self.create_timer(wait, self.next_command)


def main() -> None:
    rclpy.init()
    node = SimonSays()
    try:
        rclpy.spin(node)
    except (SystemExit, KeyboardInterrupt):
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
