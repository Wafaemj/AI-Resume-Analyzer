from typing import List, Dict, Any, Optional
import urllib.parse


def publish_job_offer(
    job_id: str,
    offer_id: str,
    channels: Optional[List[str]] = None,
    site_base_url: str = "https://flint-criteria-smog.ngrok-free.dev",
) -> Dict[str, Any]:
    """
    Génère le package de publication multicanal et les liens UTM de tracking.
    Conforme à la spécification section 4.3 :
    utm_source={channel} · utm_medium=job_board · utm_campaign={job_id}
    """
    if not channels:
        channels = ["linkedin", "site_carriere", "indeed", "rekrute"]

    clean_job_id = urllib.parse.quote(job_id)
    published_results = []
    utm_links = {}

    for channel in channels:
        ch_lower = channel.lower().strip()
        medium = "site_carriere" if ch_lower == "site_carriere" else "job_board"
        
        # Build tracking URL
        utm_url = (
            f"{site_base_url}/jobs/{clean_job_id}"
            f"?utm_source={ch_lower}"
            f"&utm_medium={medium}"
            f"&utm_campaign={clean_job_id}"
        )
        
        utm_links[ch_lower] = utm_url

        published_results.append({
            "platform": ch_lower,
            "status": "PUBLISHED",
            "url": utm_url,
            "message": f"Offre prête et configurée avec tracking UTM pour {ch_lower.capitalize()}."
        })

    return {
        "job_id": job_id,
        "offer_id": offer_id,
        "total_channels": len(published_results),
        "utm_links": utm_links,
        "channels": published_results,
    }
