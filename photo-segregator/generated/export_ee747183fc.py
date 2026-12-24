from datetime import datetime
from typing import List, Dict, Any, Optional

def export_selection(db, person_names: List[str], group_by: str, date_start: Optional[str], date_end: Optional[str], dedupe: str) -> List[Dict[str, str]]:
    if not person_names:
        raw_photos = db.photos_for_people([])
    else:
        raw_photos = db.photos_for_people(person_names)

    requested_set = set(person_names)
    start_date = datetime.strptime(date_start, "%Y-%m-%d").date() if date_start else None
    end_date = datetime.strptime(date_end, "%Y-%m-%d").date() if date_end else None

    filtered_photos = []
    for photo in raw_photos:
        taken_str = photo.get("taken_at")
        if start_date or end_date:
            if not taken_str:
                continue
            try:
                taken_dt = datetime.strptime(taken_str, "%Y-%m-%d").date()
            except ValueError:
                continue
            if start_date and taken_dt < start_date:
                continue
            if end_date and taken_dt > end_date:
                continue

        photo_people = set(photo.get("people", []))
        if group_by == "group":
            if not requested_set.issubset(photo_people):
                continue
        
        filtered_photos.append(photo)

    results = []
    seen_photo_ids = set()

    for photo in filtered_photos:
        photo_id = photo.get("photo_id")
        taken_str = photo.get("taken_str", photo.get("taken_at", ""))
        year = taken_str[:4] if len(taken_str) >= 4 else ""
        month = taken_str[5:7] if len(taken_str) >= 7 else ""
        photo_people = photo.get("people", [])
        
        matched_folders = set()

        if group_by == "person":
            for name in person_names:
                if name in photo_people:
                    matched_folders.add(str(name))
        elif group_by == "group":
            if requested_set and requested_set.issubset(set(photo_people)):
                folder_str = " + ".join(sorted(list(requested_set)))
                matched_folders.add(folder_str)
            elif not requested_set:
                matched_folders.add("")
        elif group_by == "year":
            if year:
                matched_folders.add(str(year))
        elif group_by == "year_month":
            if year and month:
                matched_folders.add(f"{year}/{month}")
        elif group_by == "person_year":
            for name in person_names:
                if name in photo_people and year:
                    matched_folders.add(f"{name}/{year}")

        sorted_folders = sorted(list(matched_folders))

        if dedupe == "primary":
            if sorted_folders and photo_id not in seen_photo_ids:
                seen_photo_ids.add(photo_id)
                results.append({"photo_id": str(photo_id), "folder": sorted_folders[0]})
        elif dedupe == "duplicate":
            for folder in sorted_folders:
                results.append({"photo_id": str(photo_id), "folder": folder})

    return results
