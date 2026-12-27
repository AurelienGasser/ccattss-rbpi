#!/bin/bash

# pan
echo 2 > /sys/class/pwm/pwmchip0/export || echo 'Already enabled?'
sleep 2
echo 20000000  > /sys/class/pwm/pwmchip0/pwm2/period
echo 1500500  > /sys/class/pwm/pwmchip0/pwm2/duty_cycle
echo 1  > /sys/class/pwm/pwmchip0/pwm2/enable

# tilt
echo 3 > /sys/class/pwm/pwmchip0/export || echo 'Already enabled?'
sleep 2
echo 20000000  > /sys/class/pwm/pwmchip0/pwm3/period
echo 1500500  > /sys/class/pwm/pwmchip0/pwm3/duty_cycle
echo 1  > /sys/class/pwm/pwmchip0/pwm3/enable
