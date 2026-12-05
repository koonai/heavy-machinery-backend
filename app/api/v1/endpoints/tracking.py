from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict, List
import json
from datetime import datetime

router = APIRouter(prefix="/ws", tags=["Tracking"])

class TrackingConnectionManager:
    def __init__(self):
        # เก็บการเชื่อมต่อของหน้าจอ Provider แยกตาม provider_id
        self.provider_connections: Dict[int, List[WebSocket]] = {}
        # เก็บสถานะล่าสุดของรถแต่ละคันไว้ในหน่วยความจำ (เผื่อ Provider เพิ่งเปิดหน้าเว็บเข้ามาดู)
        self.latest_vehicle_status: Dict[int, Dict[int, dict]] = {}

    async def connect_provider(self, provider_id: int, websocket: WebSocket):
        await websocket.accept()
        if provider_id not in self.provider_connections:
            self.provider_connections[provider_id] = []
        self.provider_connections[provider_id].append(websocket)

        # ส่งข้อมูลล่าสุดที่มีอยู่ทั้งหมดให้ Provider ทันทีที่เปิดหน้าจอ
        current_fleet = list(self.latest_vehicle_status.get(provider_id, {}).values())
        await websocket.send_text(json.dumps({
            "type": "INITIAL_FLEET",
            "data": current_fleet
        }))

    def disconnect_provider(self, provider_id: int, websocket: WebSocket):
        if provider_id in self.provider_connections:
            if websocket in self.provider_connections[provider_id]:
                self.provider_connections[provider_id].remove(websocket)

    async def broadcast_vehicle_update(self, provider_id: int, vehicle_data: dict):
        # อัปเดตสถานะล่าสุดในหน่วยความจำ
        if provider_id not in self.latest_vehicle_status:
            self.latest_vehicle_status[provider_id] = {}
        
        machinery_id = vehicle_data["machinery_id"]
        vehicle_data["updated_at"] = datetime.now().strftime("%H:%M:%S")
        self.latest_vehicle_status[provider_id][machinery_id] = vehicle_data

        # ส่งข้อมูลอัปเดตไปยังทุกหน้าจอของ Provider บริษัทนี้ทันที
        if provider_id in self.provider_connections:
            message = json.dumps({
                "type": "VEHICLE_UPDATE",
                "data": vehicle_data
            })
            for connection in self.provider_connections[provider_id]:
                try:
                    await connection.send_text(message)
                except Exception:
                    pass

manager = TrackingConnectionManager()

# 1. Endpoint สำหรับหน้าเว็บ Provider เข้ามาเกาะรอรับข้อมูลสด
@router.websocket("/provider/{provider_id}")
async def provider_tracking_ws(websocket: WebSocket, provider_id: int):
    await manager.connect_provider(provider_id, websocket)
    try:
        while True:
            # รอรับข้อความเพื่อรักษาการเชื่อมต่อ (Keep-alive)
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect_provider(provider_id, websocket)

# 2. Endpoint สำหรับแอปคนขับ (Driver) ส่งพิกัดและสถานะรถเข้ามา
@router.websocket("/driver/{provider_id}")
async def driver_location_ws(websocket: WebSocket, provider_id: int):
    await websocket.accept()
    try:
        while True:
            raw_data = await websocket.receive_text()
            data = json.loads(raw_data)
            # คาดหวัง JSON เช่น:
            # {
            #   "machinery_id": 1,
            #   "machinery_name": "รถขุด Komatsu PC200",
            #   "driver_name": "สมชาย ใจดี",
            #   "status": "working", // traveling, working, idle
            #   "lat": 12.7123,
            #   "lng": 101.1456,
            #   "speed": 45.5,
            #   "location_text": "นิคมฯ มาบตาพุด"
            # }
            await manager.broadcast_vehicle_update(provider_id, data)
    except WebSocketDisconnect:
        pass
