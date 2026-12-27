# Warung Selera Jalanan

**Docker-Based IoT Food Stall Ordering and Monitoring System**

## Project Description

Warung Selera Jalanan is an IoT-based food stall system developed using Flask, Docker and MQTT. It allows customers to place food orders online while monitoring fridge temperature and delivery status.

## Features

- Online food ordering system.
- Food menu and drink selection.
- Real-time fridge temperature monitoring.
- High-temperature alerts.
- Delivery status tracking.
- MQTT communication between IoT devices and the web application.
- Docker containerisation using Docker Compose.

## Technologies Used

- Python (Flask)
- Docker and Docker Compose
- MQTT (Mosquitto)
- HTML, CSS and JavaScript
- ESP32 and DHT22 Sensor
- Google Sites

## Project Structure

```text
stall-starter/
├── web/
├── fridge-sim/
├── delivery-sim/
├── mosquitto/
├── compose.yaml
└── .gitignore
```

## How to Run

1. Install Docker Desktop.
2. Clone this repository:

```bash
git clone https://github.com/harithmkay/warung-selera-jalanan-devops-52227124792-.git
```

3. Open the project folder:

```bash
cd warung-selera-jalanan-devops-52227124792-
```

4. Configure your environment variables in a local `.env` file. Use your own MQTT credentials.

5. Start the application:

```bash
docker compose up -d
```

6. Open the website:

```text
http://localhost:8080
```

## Project Objective

To develop a Docker-based food stall management system that integrates online ordering, IoT fridge monitoring and delivery tracking.

## Developer

**Name:** Muhammad Harith Hakim bin Mohd Khairy

**Student ID:** 52227124792

**Project:** Warung Selera Jalanan

---

*Developed as part of the DevOps Essentials Practical Test.*
