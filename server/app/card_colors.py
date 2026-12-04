def colors_from_card(card):
    if isinstance(card.get("colors"), list): return card["colors"]
    faces = card.get("card_faces") or []
    if faces and all(isinstance(face.get("colors"), list) for face in faces):
        return sorted({color for face in faces for color in face["colors"]})
    return None
