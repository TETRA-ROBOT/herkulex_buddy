"""따라쟁이: 1번 서보를 손으로 돌리면 2번 서보가 똑같이 따라 해요.

    ros2 run herkulex_buddy follow_me
    ros2 run herkulex_buddy follow_me --ros-args -p leader:=1 -p follower:=2 -p mirror:=true

토픽을 '듣고(subscribe)' 다른 토픽에 '말하는(publish)' 로봇의 기본 모양이에요.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from herkulex_buddy_interfaces.msg import BuddyStates, Move


class FollowMe(Node):
    def __init__(self) -> None:
        super().__init__('follow_me')
        self.leader = self.declare_parameter('leader', 1).value
        self.follower = self.declare_parameter('follower', 2).value
        self.mirror = self.declare_parameter('mirror', False).value  # 거울처럼 반대로
        self.last_angle = None
        self.move_pub = self.create_publisher(Move, 'buddy/move', 10)
        self.say_pub = self.create_publisher(String, 'buddy/say', 10)
        self.create_subscription(BuddyStates, 'buddy/states', self.on_states, 10)
        # 대장은 힘을 빼서 손으로 돌릴 수 있게!
        self.setup_timer = self.create_timer(1.0, self.relax_leader_once)
        self.get_logger().info(f'👑 {self.leader}번을 손으로 돌려 보세요. {self.follower}번이 따라 해요!')

    def relax_leader_once(self) -> None:
        self.say_pub.publish(String(data=f'relax {self.leader}'))
        self.say_pub.publish(String(data=f'color {self.leader} yellow'))
        self.setup_timer.cancel()

    def on_states(self, msg: BuddyStates) -> None:
        leader = next((b for b in msg.buddies if b.id == self.leader and b.online), None)
        if leader is None:
            return
        angle = -leader.angle if self.mirror else leader.angle
        if self.last_angle is not None and abs(angle - self.last_angle) < 2.0:
            return  # 조금 흔들린 건 무시해요
        self.last_angle = angle
        self.move_pub.publish(Move(id=self.follower, angle=float(angle), seconds=0.15))


def main() -> None:
    rclpy.init()
    node = FollowMe()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
