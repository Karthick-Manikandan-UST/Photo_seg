from collections import defaultdict
from typing import List, Dict, Any, Optional

def export_selection(db, person_names: List[str], group_by: str, date_start: Optional[str], date_end: Optional[str], dedupe: str) -> List[Dict[str, str]]:
    if not person_names:
        return []

    raw_photos = db.photos_for_people(person_names)
    
    # Filter by date range if specified
    filtered_photos = []
    for p in raw_photos:
        taken = p.get("taken_at")
        if not taken:
            continue
        if date_start and taken < date_start:
            continue
        if date_end and taken > date_end:
            continue
        filtered_photos.append(p)

    requested_set = set(person_names)
    candidates = []

    for p in filtered_photos:
        photo_id = str(p["photo_id"])
        taken_at = p["taken_at"]
        people_in_photo = set(p.get("people", []))
        year = taken_at[:4]
        month = taken_at[5:7]

        # Determine matching folders for this photo based on group_by
        folders = []

        if group_by == "person":
            matched = sorted(list(requested_set.intersection(people_in_photo)))
            for name in matched:
                folders.append(name)

        elif group_by == "group":
            if requested_set.issubset(people_in_photo):
                folder_str = " + ".join(sorted(list(requested_set)))
                folders.append(folder_str)

        elif group_by == "year":
            if requested_set.intersection(people_in_photo):
                folders.append(year)

        elif group_by == "year_month":
            if requested_set.intersection(people_in_photo):
                folders.append(f"{year}/{month}")

        elif group_by == "person_year":
            matched = sorted(list(requested_set.intersection(people_in_photo)))
            for name in matched:
                folders.append(f"{name}/{year}")

        for f in folders:
            candidates.append((photo_id, f))

    # Handle deduplication
    if dedupe == "primary":
        # Each photo appears at most once, using the first matching folder in sorted order of folders
        photo_to_folders = defaultdict(list)
        for photo_id, folder in candidates:
            photo_to_folders[photo_id].append(folder)
        
        result = []
        for photo_id in sorted(photo_to_folders.keys()):
            unique_sorted_folders = sorted(list(set(photo_to_folders[photo_id])))
            result.append({"photo_id": photo_id, "folder": unique_sorted_folders[0]})
        return result
    else:
        # "duplicate" mode: allow all valid (photo, folder) pairs, distinct
        seen = set()
        result = []
        for photo_id, folder in candidates:
            item = (photo_id, folder)
            if item not in seen:
                seen.add(item)
                result.append({"photo_id": photo_id, "folder": folder})
        return result
