from glob import glob

from setuptools import find_packages, setup

package_name = 'herkulex_buddy'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/motions', glob('motions/*.json')),
        ('share/' + package_name + '/examples', glob('examples/*.py') + glob('examples/*.md')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='johny',
    maintainer_email='dkswndud1992@naver.com',
    description='Beginner and kid friendly ROS 2 package for HerkuleX smart servos',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'buddy_node = herkulex_buddy.buddy_node:main',
            'simon_says = herkulex_buddy.ros_examples.simon_says:main',
            'follow_me = herkulex_buddy.ros_examples.follow_me:main',
            'buddy_doctor = herkulex_buddy.doctor:main',
            'hovis_node = herkulex_buddy.hovis_node:main',
        ],
    },
)
