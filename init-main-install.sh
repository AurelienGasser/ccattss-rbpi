#!/bin/sh

sudo cp ./init-main.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable init-main
sudo systemctl start init-main

