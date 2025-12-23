# backend/app/routers/groups.py
from fastapi import APIRouter, HTTPException
from app.db import get_conn

router = APIRouter(prefix="/api/groups", tags=["groups"])


@router.get("/{group_no}/grid")
def get_group_grid(group_no: int):
    """
    그룹 4x4(16칸) 그리드 조회(E-8)
    - 항상 16칸 반환 (cctv_index=1..16)
    - 각 칸:
      - CCTV가 있으면 cctv + active_event(status='NEW' 최신 1건)
      - 없으면 cctv:null, active_event:null
    - 추가 필드:
      - slot_status: EMPTY | CONNECTED
      - no_signal: bool (FE NO SIGNAL 표시용)
    """
    if group_no < 1 or group_no > 16:
        raise HTTPException(status_code=400, detail="group_no must be between 1 and 16")

    cctv_sql = """
    SELECT
      id, group_no, cctv_index, device_id, location, status, is_primary, created_at, updated_at
    FROM cctv
    WHERE group_no=%s
    ORDER BY cctv_index ASC
    """

    active_sql = """
    SELECT
      e.id, e.event_code, e.cctv_id, e.level, e.event_type, e.confidence, e.detected_at, e.status, e.created_at
    FROM (
      SELECT ev.cctv_id, MAX(ev.id) AS max_event_id
      FROM event ev
      JOIN cctv cc ON cc.id = ev.cctv_id
      WHERE cc.group_no = %s AND ev.status = 'NEW'
      GROUP BY ev.cctv_id
    ) t
    JOIN event e ON e.id = t.max_event_id
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(cctv_sql, (group_no,))
                cctvs = cur.fetchall() or []

                cur.execute(active_sql, (group_no,))
                actives = cur.fetchall() or []
        finally:
            conn.close()

        cctv_by_index: dict[int, dict] = {}
        for c in cctvs:
            idx = int(c["cctv_index"])
            cctv_by_index[idx] = c

        active_by_cctv_id: dict[int, dict] = {}
        for e in actives:
            cid = int(e["cctv_id"])
            active_by_cctv_id[cid] = e

        slots = []
        for i in range(1, 17):
            c = cctv_by_index.get(i)
            if not c:
                slots.append(
                    {
                        "slot": i,
                        "slot_status": "EMPTY",
                        "no_signal": True,
                        "cctv": None,
                        "active_event": None,
                    }
                )
                continue

            cctv_id = int(c["id"])
            slots.append(
                {
                    "slot": i,
                    "slot_status": "CONNECTED",
                    "no_signal": False,
                    "cctv": c,
                    "active_event": active_by_cctv_id.get(cctv_id),
                }
            )

        return {"ok": True, "data": {"group_no": group_no, "count": 16, "items": slots}}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
