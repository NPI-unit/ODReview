# Contract: Paket `.odrpkg`

Zip. Hin (Besitzer → Reviewer):
```
manifest.json      {app_version, schema: 2, study, study_version, created_at, images: [{name, sha256}], with_images}
study.json         Studie (Einstellungen)
study.sig          Signatur des Besitzers
review_key.json    {key_id, name, study, version, signature}
cache/<stem>_cellpose.npz, _contrast.jpg, _pale.json
reviews/<stem>_review.json   nur Objekte, keine Urteile anderer (bei blind)
images/…           optional
```
Rück (Reviewer → Besitzer): `manifest.json`, `review_key.json`, `reviews/` mit den Urteilen des
Reviewers (`by[key_id]`), `image_labels`, gezeichnete Objekte, Notizen.

## Zusammenführen beim Besitzer
- Signatur des Studien-Teils prüfen, Key prüfen, Studienversion vergleichen
  (älter → Hinweis „Paket veraltet“, Urteile trotzdem übernehmbar).
- Urteile werden pro `key_id` eingefügt, nie überschrieben; neu gezeichnete Objekte über IoU ≥ 0,5
  einem bestehenden zugeordnet, sonst neues Objekt.
- Danach: strittige Objekte zählen, Konfliktrunde anbieten, Kappa neu.
