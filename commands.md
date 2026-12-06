## CAN

sudo modprobe can
sudo modprobe slcan
sudo modprobe can_raw

sudo slcand -o -c -s6 /dev/ttyACM0 can0
### ou
sudo slcand -l -c -s6 /dev/ttyACM0 can0 # listen-only

sudo ip link set can0 up

candump can0

## VCAN

sudo modprobe vcan
sudo ip link add dev vcan0 type vcan
sudo ip link set vcan0 up

canplayer -I candump-2026-09-12_152132.log vcan0=can0

## Dashboard de test

# Dans un autre terminal, lancer le simulateur OBD (voir can_simulator/README.md)
python3 -m can_simulator --scenario city
