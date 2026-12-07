# SD-14 — Image Content and Source Representation

> **Solution Design — 2026-12-06**
>
> Preserve what the PDF and PyMuPDF actually expose about each image: occurrence, resource, encoded payload, decoded pixels, color representation, mask relationships, dimensions, and placement transform. Metadata, extracted bytes, decoded pixels, and rendered appearance are distinct evidence products.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-14 — Image Content and Source Representation |
| Group | Image and Figure Reconstruction (PD-13–PD-17) |
| Status | Solution design complete for source/resource identity, payload and decode evidence, metadata, masks, colorspaces, transforms, and explicit availability/failure states; raw-payload artifact qualification remains incomplete |
| Evidence baseline | PyMuPDF 2.2; MuPDF 1.28.6; seven independent test pages |
| Implementation | No production changes authorized by this solution design |

## 1. Problem context and evidence boundary

An image in a PDF has several related but non-equivalent representations. The PDF may contain an image XObject, an inline image, a resource referenced through a page or Form XObject, an image mask, a soft mask, or a repeated placement of one resource. PyMuPDF exposes different parts of this information through occurrence-oriented page APIs, resource inventories, document-level extraction, pixmap decoding, and text-dictionary image blocks.

The design must preserve those distinctions. It must be possible to answer independently:

- What image occurrence was painted, and where?
- Which resource, if any, is associated with that occurrence?
- What encoded payload can be extracted from that resource or occurrence?
- What metadata and PDF dictionary facts describe the source representation?
- What decoded pixel representation can be produced?
- What mask or transparency information is present, and can it be safely combined?
- Which transforms, colorspaces, and conversions affect the visible result?
- Which facts are unavailable, ambiguous, or failed?

A decoded preview is not the original payload. A resource is not a placement. A mask is not necessarily an ordinary image component. A successful extraction does not establish the semantic content of the image.

### 1.1 Evidence roles

Keep these evidence classes separate:

1. **Occurrence evidence:** one displayed image placement, with its occurrence identity, bbox, transform, sequence number, dimensions, colorspace information, digest, and resource xref when available.
2. **Resource evidence:** the PDF image resource and its dictionary, resource name, dimensions, filters, colorspace, bit depth, and references to masks or other related objects.
3. **Encoded payload evidence:** the exact byte sequence returned by image extraction, its byte length and digest, and its reported extension/encoding metadata.
4. **Decoded pixel evidence:** pixmap dimensions, colorspace, channel count, alpha state, stride, and sample digest.
5. **Mask evidence:** the mask's own resource identity, dictionary, dimensions, samples, and relationship to the image; composition is a separate derived outcome.
6. **Converted/rendered evidence:** explicitly converted pixmaps, extracted image previews, page renders, or other visual projections, each with its conversion/render settings.
7. **Availability and failure evidence:** the exact API operation, input identity, result state, and error. Failure of one representation does not invalidate other representations.

### 1.2 Ownership boundaries

- **PD-00:** source identity, page identity, coordinate spaces, and page transformations.
- **PD-13 / SD-13:** image/figure region candidates, occurrence placement, and region geometry.
- **PD-14 / SD-14:** image resource identity, encoded payload, metadata, mask relationships, decoding, colorspace, and transform preservation.
- **PD-15 / SD-15:** composition and spatial relationships among image, vector, text, and other figure components.
- **PD-16 / SD-16:** caption, label, and prose-reference relationships.
- **PD-17 / SD-17:** vector drawing reconstruction.
- **PD-20–PD-22:** uncertainty, provenance, and completeness.

SD-14 does not identify what an image depicts, infer a figure's meaning, classify a diagram, or associate an image with a caption. It provides source-representation evidence to those owning problems.

## 2. PyMuPDF 2.2 capabilities and observed behavior

The supplied artifacts report PyMuPDF **2.2** and MuPDF **1.28.6**. All probed document-level and page-level methods were available in that runtime.

| API / evidence source | Information exposed | Constraint |
|---|---|---|
| `Page.get_image_info(hashes=True, xrefs=True)` | Per-occurrence bbox, transform, width/height, colorspace and name, x/y resolution, bits per component, size, digest, mask indication, sequence number, and xref. | Xref may be zero; the record is occurrence evidence, not the full PDF resource dictionary or encoded payload. |
| `Page.get_images(full=True)` | Resource xref, soft-mask xref, dimensions, bit depth, colorspace, resource name, filter, and related tuple fields. | Resource rows can repeat; they do not establish visible placement or semantic identity. |
| `Page.get_image_rects(xref, transform=True)` | Placement rectangles and transforms associated with a resource lookup. | Must be correlated with occurrence records; repeated/aliased results were observed. |
| `Page.get_text("dict", sort=False)` | Image blocks with bbox, dimensions, extension/colorspace metadata, and an `image` byte payload when returned by the API. | The block bbox can differ from the occurrence bbox in `get_image_info()`; retain both rather than treating either as a replacement. |
| `Document.extract_image(xref)` | Extracted image bytes plus metadata including extension, width, height, colorspace, resolution, bit depth, size, and soft-mask reference where present. | Requires an addressable resource xref; it is not applicable to xref-zero occurrences. |
| `Pixmap(document, xref)` | Decoded pixel representation with dimensions, colorspace, channel count, alpha, stride, and samples. | Construction, sample access, and serialization to a chosen output format are separate operations and can fail independently. |
| `Pixmap(document, smask_xref)` | Decoded mask representation when the mask resource is addressable. | Availability does not establish geometric compatibility with the associated image. |
| `Pixmap(color_pixmap, mask_pixmap)` | A derived alpha/mask composition when the pixmaps satisfy the constructor's constraints. | Composition can fail when dimensions or alpha/channel preconditions do not match. |
| `Document.xref_object()`, `xref_get_key()`, `xref_is_stream()`, `xref_stream()` | PDF object/dictionary and stream-level evidence for resource and mask investigation. | Preserve raw object facts; do not infer image semantics from dictionary keys alone. |
| `Document.get_page_images(pno, full=True)` | Document-level page resource inventory, including extended resource details. | Another resource-oriented view, not a replacement for occurrence-level observations. |

### 2.1 Runtime signatures captured

The 2.2 artifacts recorded these signatures:

- `Document.extract_image(xref)`
- `Document.xref_object(xref, compressed=0, ascii=0)`
- `Document.xref_get_key(xref, key)`
- `Document.xref_is_stream(xref=0)`
- `Document.xref_stream(xref)`
- `Document.get_page_images(pno, full=False)`
- `Page.get_image_info(hashes=False, xrefs=False)`
- `Page.get_image_rects(name, transform=False)`

The artifacts also confirm the availability of `Page.get_text()`, `Page.get_pixmap()`, `Page.get_bboxlog()`, and the extended drawing APIs used for independent placement and rendering comparisons.

## 3. Image source-representation solution

### 3.1 Establish occurrence identity before resource identity

Use the occurrence record from `get_image_info()` as the anchor for each displayed placement. Preserve its sequence number, bbox, transform, dimensions, colorspace name/value, resolution, bit depth, size, digest, mask flag, and xref exactly as returned.

An occurrence xref of zero is a valid observation. It means that the occurrence cannot be linked through that field to an addressable resource xref; it does not mean that the image is absent. Do not synthesize an xref from a nearby resource, matching dimensions, or visual similarity.

Preserve repeated placements independently even when their xrefs and digests are identical. The same source payload may be placed at different positions, scales, orientations, or sequence positions.

### 3.2 Preserve resource and PDF-object evidence

For each addressable image resource, retain the original resource row and the resource xref. Preserve the associated mask xref and relevant dictionary facts independently, including:

- image subtype and stream identity;
- width, height, and bits per component;
- colorspace declaration and any indexed colorspace lookup reference;
- filter and decode parameters;
- soft-mask, image-mask, or other mask references;
- interpolation and decode information where present;
- resource name and page/Form resource context where available.

The resource inventory may contain repeated rows for one xref or resources that have no visible occurrence. Retain row provenance and multiplicity; any deduplicated view is a projection and must preserve its mapping to all original rows.

A resource dictionary is source evidence, not a claim that the resource was painted on the page. Resource-to-occurrence association must be supported by the page occurrence evidence and any independent correlation available.

### 3.3 Preserve encoded payloads as source evidence

For an addressable resource, retain the byte payload returned by `Document.extract_image(xref)` without re-encoding it. Record the exact payload byte length and a cryptographic digest over those exact bytes. Preserve the API-reported extension, dimensions, colorspace, resolution, bit depth, size, and mask reference alongside the payload.

For an occurrence with xref zero, use the image bytes exposed by its corresponding text-dictionary image block when available. Preserve that payload and its own bbox/metadata as a distinct observation. If no payload is exposed, retain the occurrence metadata and mark payload availability as unavailable; do not invent a resource reference.

Do not treat a payload extracted from a resource as proof that it is byte-for-byte identical to the bytes exposed by a page image block. Compare digests only when both payloads were actually captured, and retain differences as evidence.

The source payload is immutable evidence. Any re-encoded or converted output is a separate derived asset with its own digest and conversion provenance.

### 3.4 Preserve decoded pixels separately

A pixmap is a decoded representation, not the encoded source. Where decoding succeeds, retain:

- pixel width and height;
- colorspace identity;
- channel count and alpha state;
- stride and sample length;
- digest of the decoded samples;
- the exact decoding API and source resource identity.

Separate pixmap construction from subsequent serialization. A failure to serialize a pixmap as PNG or another chosen format must not be reported as a failure to construct or decode the pixmap.

When a preview requires a colorspace conversion, preserve the original decoded pixmap facts and record the target colorspace and conversion outcome separately. Never replace the source payload or original colorspace facts with the converted preview.

### 3.5 Preserve masks and transparency relationships

Distinguish at least:

- a soft mask referenced by `SMask`;
- an image mask indicated by `ImageMask`;
- other mask or decode semantics exposed by the PDF dictionary;
- an alpha channel already present in a decoded pixmap.

Preserve each mask's own xref, dictionary, dimensions, colorspace/channel information, decoded samples, and extraction/decoding outcome. Preserve the relationship from the color image to the mask as a source dictionary relationship, not as an assumed pixel-aligned composition.

Attempt a combined color/alpha representation only when the source relationship and pixmap compatibility are established. If dimensions, origin, transform, channel, or alpha constraints are incompatible or unknown, retain separate assets and mark the composite unresolved or failed. Do not stretch, crop, tile, or resample the mask to force a result without independent evidence for that mapping.

### 3.6 Preserve placement transforms and coordinate frames

Retain the exact six-component occurrence transform and its bbox. The transform carries placement scale, orientation, translation, and possible skew; the bbox is only the axis-aligned extent of the placement.

Keep the original page-space coordinates and the local image transform separate from page rotation and any derived figure-local frame. Do not normalize a rotated or skewed image by mutating its source transform. Any derived normalized representation must state the source and target frames and retain the original transform.

The `get_text("dict")` image-block bbox and the `get_image_info()` occurrence bbox are separate observations. In the supplied `a2_p09` artifact, the first occurrence bbox is materially larger than the corresponding image-block bbox. Preserve both values and their provenance; do not silently choose one as universally authoritative.

### 3.7 Correlate representations without collapsing them

Use available evidence to establish relationships among:

- occurrence records;
- resource rows and PDF object references;
- extracted payloads;
- decoded pixmaps;
- masks;
- text-dictionary image blocks;
- resource placement lookup results;
- paint-log image events.

A correlation can be supported, ambiguous, conflicting, or unavailable. The relation must not discard either endpoint. Repeated resource rows and repeated placement results must not inflate the number of distinct visible occurrences.

## 4. Findings from the supplied artifacts

### 4.1 Repeated resources and tiny image objects

Several pages expose image occurrences whose reported source dimensions are only 2 by 2 pixels, while the placement transforms scale them to much larger page-space extents. For example, `a2_p09`, `bigler_p314`, `e_equations`, and `t_quantities` contain repeated 2-by-2 image occurrences with distinct placement transforms.

The reported pixel dimensions must not be substituted for displayed dimensions. Preserve source pixel dimensions and page-space placement geometry as different facts.

The quantities fixture contains sixteen occurrences with one occurrence xref and multiple resource rows. The electricity and equation fixtures also contain multiple resource rows and repeated placements. This confirms that resource count, occurrence count, and distinct payload count are different quantities.

### 4.2 Xref-zero occurrence

The chemistry fixture contains an occurrence with xref zero, while the occurrence record still includes bbox, transform, dimensions, colorspace, resolution, bit depth, size, and digest. The page's text-dictionary image-block inventory also contains eleven blocks.

The xref-zero occurrence must remain in the image inventory. `Document.extract_image(xref)` and `Pixmap(document, xref)` are not resource extraction paths for xref zero; a separately captured block payload or other source access is required.

### 4.3 CMYK decoding and preview conversion

The chemistry fixture's addressable image resources report DeviceCMYK. `Document.extract_image()` reports available JPEG payload metadata for those resources. The exploration record then reports `ValueError: unsupported colorspace for 'png'` from `Pixmap.tobytes("png")`.

The traceback identifies PNG serialization as the failing operation after the pixmap object was constructed and its properties were read. The artifact's combined `pixmap` status therefore conflates pixmap construction/sample access with PNG serialization. The correct design conclusion is not that CMYK pixmap decoding failed; it is that the chosen PNG serialization path did not support that colorspace. A conversion outcome must be recorded separately.

### 4.4 Soft-mask incompatibility

The artifacts report successful extraction and pixmap creation for multiple masked resources, and successful construction of separate mask pixmaps. In many cases the color resource is 2 by 2 while the associated mask pixmap is hundreds of pixels wide. Direct pixmap composition fails with a color/mask size mismatch. One equation-fixture composition also fails because the color pixmap already has an alpha channel.

These results establish that the existence of an `SMask` reference and successful decoding of both objects do not prove that direct pixmap composition is valid. Preserve the original mask relationship and both representations; do not manufacture a combined image.

### 4.5 Exploration artifact capture limitation

The exploration script passes `Document.extract_image()` and `Page.get_text("dict")` results through a recursive serializer that converts byte strings into metadata dictionaries before the later payload-saving code examines them. Consequently, the committed JSON contains resource metadata and occurrence-level image digest/size observations, but it does not preserve exact encoded-payload byte digests or the expected raw extracted payload files through that path. The text-dictionary image blocks likewise reach the later capture step without their original byte values; their payload status is recorded as unavailable.

This is a limitation of the evidence collector, not proof that PyMuPDF did not return payload bytes. The current artifact set therefore does **not** qualify byte-for-byte payload persistence for either extraction path. Preserve this qualification gap until raw payload capture is independently demonstrated. Do not describe the source payload as archived merely because the API returned an available status or metadata.

## 5. Difficult cases and required handling

| Case | Required handling |
|---|---|
| xref-zero / inline occurrence | Preserve occurrence metadata; capture block payload if actually available; otherwise mark payload unavailable. |
| Repeated placements | Preserve one occurrence per placement; share resource identity without merging placement records. |
| Repeated resource rows | Retain original rows and multiplicity; any unique-resource view maps back to every row. |
| Resource without visible occurrence | Preserve as resource evidence only; do not invent a displayed placement. |
| CMYK / DeviceN / indexed colorspace | Preserve original colorspace and payload; record conversion to preview colorspace separately. |
| PNG/JPEG serialization failure | Report the exact failing operation; do not downgrade successful extraction or pixmap construction. |
| Soft mask with different dimensions | Preserve separate image and mask; no implicit resize, crop, or composition. |
| Existing pixmap alpha plus soft mask | Preserve both facts; composition remains unresolved unless API preconditions and source semantics support it. |
| ImageMask / stencil image | Preserve mask semantics and decode information; do not treat it as an ordinary color image. |
| Indexed colorspace | Preserve the lookup/palette relationship and source colorspace declaration; do not flatten the source metadata to a generic RGB label. |
| Rotated or skewed placement | Preserve transform and page-space bbox independently. |
| Different image-block and occurrence bboxes | Retain both observations and record the discrepancy. |
| Corrupt or unsupported resource | Preserve resource identity and exact failure; other occurrences/resources on the page remain usable. |
| Payload unavailable but visual render exists | Keep the render as visual evidence; do not claim source-payload extraction succeeded. |
| Payload extracted but preview unavailable | Preserve the source bytes and metadata; preview failure does not mean content loss. |
| Mask unavailable | Preserve the image payload and mark transparency representation incomplete. |
| Unknown colorspace or filter | Preserve raw dictionary/API values and mark interpretation unsupported; do not normalize speculatively. |

## 6. Invariants

1. Occurrence, resource, payload, decoded-pixel, mask, and rendered-preview identities remain distinct.
2. Every occurrence, including xref zero, remains addressable in the page inventory.
3. Repeated placements are preserved even when xref, digest, or payload is shared.
4. Resource rows are not assumed to be unique and are not assumed to represent visible placements.
5. Original encoded bytes are never replaced by decoded or re-encoded pixels.
6. Every digest is computed over the exact representation it names; encoded-payload and decoded-sample digests are not interchangeable.
7. Source colorspace, dimensions, bit depth, filters, and mask references remain traceable to the original resource evidence.
8. Pixmap construction, sample access, colorspace conversion, output serialization, and mask composition have separate outcomes.
9. A failed preview conversion does not invalidate a successfully extracted source payload or decoded pixmap.
10. A mask is not combined with an image unless the source relationship and composition constraints are supported.
11. Original placement transforms and page-space coordinates are immutable source observations.
12. Correlation failures and representation discrepancies remain explicit; no missing identity is inferred from proximity or visual similarity.
13. No semantic image description is inferred from metadata, resource names, dimensions, or payload availability.
14. Completeness cannot be asserted for a required image representation whose payload, mask, or decode evidence is unavailable or unqualified.

## 7. Validation requirements

Validation must independently qualify extraction, payload persistence, decode, conversion, mask handling, and occurrence/resource correlation. A successful API call alone is not sufficient.

| Case | Required evidence |
|---|---|
| Addressable PNG resource | Exact extracted bytes, digest, metadata, decoded pixels, and reloadable asset agree. |
| JPEG resource | Original encoded JPEG bytes remain unchanged; decoded preview is a separate projection. |
| CMYK resource | Extraction and pixmap construction are tested independently from PNG serialization and colorspace conversion. |
| Indexed resource | Palette/lookup evidence is retained and decoded appearance can be compared with the source render. |
| xref-zero occurrence | Occurrence is preserved; block payload is captured only if the API actually supplies it. |
| Repeated placements | Each occurrence retains its own bbox and transform while payload identity may be shared. |
| Repeated resource rows | Original row multiplicity and unique-resource mapping survive serialization/reload. |
| Soft mask | Image and mask identities, dimensions, transforms, and composition preconditions are asserted independently. |
| Incompatible mask | Composition failure is explicit and does not discard either source representation. |
| Existing alpha plus mask | The conflict is preserved and no invalid double-alpha composition is emitted. |
| Rotated/skewed image | Original transform and page-space bbox survive round-trip and visual comparison. |
| Resource/occurrence mismatch | Missing, extra, or ambiguous links remain explicit; no xref is fabricated. |
| Corrupt resource | Exact failure is recorded while independent page observations remain intact. |
| Payload archive | Exact original bytes are persisted, digested, reloaded, and byte-compared; metadata-only JSON is not accepted as payload evidence. |
| Conversion | Source and converted colorspaces, settings, outcomes, and digests are separately recorded. |
| End-to-end source fidelity | Representative original PDF image appearance is compared with the derived representation without using the current extraction pipeline as expected truth. |

Measure separately:

- occurrence inventory completeness;
- resource inventory completeness and row-to-resource mapping;
- occurrence-to-resource correlation coverage;
- encoded payload availability and byte-for-byte archive integrity;
- decoded-pixel availability and fidelity;
- colorspace conversion success and visual fidelity;
- mask extraction/decoding/composition coverage;
- transform and bbox preservation;
- duplicate, missing, and unresolved representation relationships;
- completeness by representation facet.

The supplied artifacts establish metadata and API availability for the investigated fixtures, but they do not close the raw-payload persistence qualification gap identified in §4.5.

## 8. Resolved decisions and explicit deferrals

| Question | Decision | Disposition |
|---|---|---|
| What identifies a displayed image placement? | The occurrence record, not the resource row. | Required now |
| Can xref zero be discarded? | No. Preserve the occurrence and mark resource identity unavailable. | Required now |
| Is `extract_image()` the same as decoding? | No. Encoded payload and pixmap are independent representations. | Required now |
| Is a PNG conversion failure a decode failure? | No. Record construction, sample access, and serialization independently. | Required now |
| Is an `SMask` reference enough to composite? | No. Preserve the relationship and validate dimensions, transform, and channel/alpha preconditions. | Required now |
| Can a preview replace the source payload? | No. The preview is a derived asset with separate provenance. | Required now |
| Are resource rows unique? | Not necessarily. Preserve source rows and multiplicity. | Required now |
| Which bbox is authoritative when image APIs differ? | Preserve each API's observation and provenance; resolve only through explicit evidence. | Required now |
| Does this design interpret image content? | No. Semantic image understanding remains outside PD-14. | Required now |

**Deferred**

- OCR, image recognition, object detection, and visual semantic labeling. Trigger: a separately approved visual-recognition requirement with an independent validation oracle.
- Automatic mask resampling or geometric repair. Trigger: a concrete PDF case with an authoritative source transform that defines the required mapping.
- Lossy image optimization or canonical image transcoding. Trigger: a consumer/storage requirement with explicit fidelity and retention policy.
- Color-management normalization across arbitrary ICC profiles and output devices. Trigger: a demonstrated consumer requirement beyond preserving the source colorspace and recording explicit conversions.
- Generalized support for malformed/unsupported PDF image encodings. Trigger: a reproducible source fixture and an approved compatibility requirement.

These deferrals do not permit loss of the original payload, silent colorspace conversion, or false completeness claims.

## 9. Dependencies

- PD-00 page/source identity and coordinate context.
- PD-13 / SD-13 image occurrence and region inventory.
- PD-15 / SD-15 composition of image and non-image figure components.
- PD-16 / SD-16 captions, labels, and prose references.
- PD-17 / SD-17 vector drawing evidence.
- PD-20–PD-22 uncertainty, provenance, and completeness.

## 10. Change history

- **2026-12-06:** Initial solution design based on PyMuPDF 2.2 / MuPDF 1.28.6 artifacts. Separated occurrence, resource, encoded payload, decoded pixels, masks, and previews; recorded xref-zero and repeated-placement behavior, CMYK serialization failure, mask-composition failures, and the exploration script's raw-payload capture limitation.


## 11. Adversarial review — payload proof and student-visible image fidelity

The source representation design is strong, but the supplied evidence collector did not retain the byte payloads it claimed to observe. This is a material qualification gap, not a minor archival detail. The learning platform must be able to reproduce the student's original instructional image rather than relying on a transient preview or an unverified metadata record.

### 11.1 Raw payload capture is an open acceptance gate

The existing artifact serialization converts byte strings to metadata before the later payload-writing step. Consequently, the current seven-page artifacts do not prove that exact bytes from Document.extract_image() or Page.get_text("dict") image blocks were persisted. Keep this status explicitly unqualified until a separate capture demonstrates all of the following:

1. Capture the actual returned byte sequence before any recursive JSON-safe conversion.
2. Persist it as a binary asset without text encoding, normalization, recompression, or format conversion.
3. Compute a digest and byte length over the exact persisted bytes.
4. Reload the asset and compare its bytes and digest with the captured API result.
5. Retain the API, source resource/occurrence identity, page, and extraction outcome that produced it.

Metadata, an `available` status, an image preview, or a digest copied from occurrence metadata is not proof of raw-payload persistence. Do not mark payload archival complete until byte-for-byte round-trip evidence exists.

### 11.2 Keep occurrence and resource extraction paths independent

For xref-zero occurrences, the text-dictionary image block is a possible payload source, not a guaranteed one-to-one match. Correlate using page, occurrence order, geometry, dimensions, and available digest evidence; retain ambiguity or mismatch. Do not substitute a nearby positive xref or assume that a block payload is the same encoded representation as Document.extract_image().

For positive xrefs, preserve the resource payload once where appropriate while retaining every occurrence-to-resource relationship. A shared payload must not collapse repeated placements or their independent transforms. Resource rows, resource aliases, and page/Form resource context remain source observations even when a deduplicated payload asset is used.

### 11.3 Separate source appearance from preview suitability

The student-facing image must preserve the source appearance, including transparency, color, orientation, clipping, and placement. A preview conversion is acceptable only as a derived display asset whose source payload and conversion provenance remain available. If the original colorspace or mask cannot be faithfully displayed by the selected preview path, expose the limitation and retain the original PDF/image evidence; do not silently substitute a distorted preview.

Mask dimensions that differ from the color image are not by themselves permission to resize or discard the mask. Preserve both resources and their source relationship. A composite is only a derived result when its alignment and composition semantics are established. If not, the original page rendering remains the faithful student-facing fallback.

### 11.4 Preserve image availability as separate facets

Track at least resource-addressability, encoded-payload availability, decoded-pixel availability, mask availability, preview-conversion availability, and page-render visibility independently. One failure must not erase successful evidence in another facet. An image may be displayable in the original page render while its extracted payload is unavailable; conversely, payload extraction may succeed while a particular preview conversion fails.

### 11.5 Additional qualification cases

Add byte-for-byte capture/reload tests for resource extraction and text-dictionary image-block payloads, including xref-zero cases; CMYK and indexed colorspaces; soft masks with mismatched dimensions; existing alpha plus soft mask; repeated resource placements; and a source image whose preview conversion fails. Include a student-view comparison proving that the selected display asset has not changed the source's visible content or silently lost transparency/color information.

## 12. Change history

- **2026-12-06:** Adversarial review elevated raw image-byte capture and byte-for-byte reload to an explicit qualification gate; clarified xref-zero correlation, independent representation availability, and source-faithful student display/fallback requirements.
