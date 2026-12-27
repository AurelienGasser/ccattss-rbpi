#!/bin/sh

sudo cp ./init-pwm.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable init-pwm
sudo systemctl start init-pwm

