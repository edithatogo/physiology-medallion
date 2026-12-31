# Public physiological source census

**Status: ongoing.** This is a source-verification tranche and reproducible search record, not a completed systematic review. Catalogue admission establishes that a source is publicly described. It does not establish downloadable data, lawful redistribution, scientific eligibility or qualification.

The canonical records are in [sources.json](../catalogue/sources.json), with exact search strings, retrieval failures and read scopes in [search-log.json](../catalogue/search-log.json). Dataset counts and modality summaries should be generated from those records. Each source has distinct metadata, acquisition, analysis and publication admissions.

## Initial execution and next contactless source

The first executable slice uses BIDMC conventional reference waveforms. Its acquisition manifest, frozen experiment definition and original execution receipts are the authority for what actually ran. This supports research on reference-waveform measurement and reliability; it cannot establish contactless sensing performance.

The highest-value small contactless follow-up is the [120 GHz VITALSENSE healthy cohort](https://github.com/Rc-W024/VS_DATASET/blob/main/HEALTHY.md). The author repository links the [CORA alternate source](https://doi.org/10.34810/data2962), alongside IEEE DataPort. The reference workstream subsequently retrieved the primary CORA API metadata. Its current version is 1.3, with explicit CC0 terms and unrestricted file entries. The exact metadata edition and expected object checksums are preserved in [the source metadata receipt](../catalogue/cora120-primary-metadata-1.3.json) and [the object manifest](../catalogue/cora120-objects-1.3.json). This supersedes the earlier secondary version-1.2 lead. Author scripts document the exact MAT field mappings; actual file encodings, per-record shapes and numerical performance remain unverified by this census. The source-specific adapter performs bounded acquisition and metadata inspection in Actions, with physiological benchmarking held.

The [age-balanced 60 GHz release](https://zenodo.org/records/18599983) is a second candidate. Its primary indexed record provides CC BY terms, object names and checksums, and documents damaged initial frames. Intake must preserve its range-FFT representation and use a constrained reviewed reader for the serialized container. Neither technical convenience nor an existing author loader removes the checksum and scientific eligibility gates.

## Important source distinctions

| Source | Verified distinction | Operational consequence |
|---|---|---|
| [24 GHz radar / Task Force Monitor](https://pmc.ncbi.nlm.nih.gov/articles/PMC7479598/) | Healthy volunteers were measured by physicians; source reference signals underwent synchronisation and resampling. | Record cohort, transformation and clock semantics. A clinical recording setting does not make this an ICU cohort. |
| [120 GHz cohort](https://pmc.ncbi.nlm.nih.gov/articles/PMC13184033/) | Released radar quantity is extracted displacement; respiratory reference is impedance; pressure measurements are intermittent cuff readings. | Do not label data raw ADC, airflow or continuous BP. |
| [MMECG](https://github.com/jinbochen0823/RCG2ECG) | Access requires a signed institutionally stamped agreement; only part of the described acquisition is released. | Metadata only until authorised access. Keep processed cardiac motion distinct from measured ECG. |
| [EMPD](https://zenodo.org/records/18765701) | Laser-assisted wrist events, facial RGB and finger PPG are paired; the archive is divided into multiple large parts. | Timestamp resolution is not measurement accuracy. Budget, biometric privacy and exact subset selection precede acquisition. |
| [OMuSense-23 publication](https://oulurepo.oulu.fi/server/api/core/bitstreams/a152854c-5491-4d3c-ab69-0b75b9f98b29/content) | Raw RGB is explicitly not provided; independent ECG/airflow ground truth was not established from the reviewed methods. | Derived sensor agreement and manoeuvre classification cannot be reported as measured-reference rate accuracy. Verify the exact data-version licence. |
| [PhysDrive canonical repository](https://github.com/WJULYW/PhysDrive-Dataset) | Full raw cohort needs an agreement. Public processed radar and a single-subject optical sample are described separately. | Do not claim cohort-wide multimodal fusion from the public optical subset. Software MIT licensing does not override data terms. |
| [COHFACE](https://zenodo.org/records/4081054) and [MMPD](https://github.com/McJackTang/MMPD_rPPG_dataset) | Public descriptions coexist with institutional access restrictions. | Catalogue admission only; do not substitute unofficial mirrors. |
| [Paediatric sleep acoustics](https://www.mdpi.com/1424-8220/25/16/5093) | Reported performance concerns sound categories. Recordings are available only on reasonable request. | No EEG-defined sleep-stage claim and no public-data acquisition. |
| [Prospective ICU video validation](https://pubmed.ncbi.nlm.nih.gov/42126775/) | A genuine critically ill cohort was evaluated; public reusable data objects were not established. | Use as translational literature evidence. Preserve coverage and reference-modality limitations. |

## Additional modalities

The catalogue adds [IMVIA-NIR](https://sites.google.com/view/ybenezeth/imvia-nir), [UBFC-rPPG](https://sites.google.com/view/ybenezeth/ubfcrppg), [L-CAS thermal monitoring](https://lcas.lincoln.ac.uk/wp/research/data-sets-software/lcas-thermal-physiological-monitoring-dataset/), [FCS21 depth sensing](https://ubi29.informatik.uni-siegen.de/usi/data_fcs21.html), and an [active acoustic respiration study](https://www.mdpi.com/1424-8220/26/17/5512).

Their permissions differ. An advertised cloud download is not a redistribution licence. L-CAS specifies noncommercial share-alike terms; FCS21 allows scientific noncommercial use but does not establish unrestricted redistribution. IMVIA-NIR describes manual alignment and saturation issues. The active acoustic study offers data only on request. These conditions are recorded separately from potential scientific relevance.

## Search and reconciliation

Searches began with the supplied source identifiers, then expanded by modality. PubMed metadata and rights-eligible PMC sections supported biomedical claims. Primary author, institutional and repository records supported released representations and access conditions. Source version and repository mirror relationships were recorded without assuming byte identity.

A false-negative PubMed exact-title query was resolved through primary web discovery followed by identifier retrieval. Some Zenodo, Figshare and IEEE DataPort endpoints were inaccessible to the available retrieval routes. The initial CORA metadata failure was subsequently resolved through the reference workstream; both the failure and recovery are preserved in the search log. An inaccessible endpoint is an execution limitation, not evidence that the dataset does not exist or that access is prohibited.

The wider systematic census remains incomplete. Next work should export and archive reproducible PubMed, Crossref, DataCite and repository searches, then perform deduplicated screening with explicit exclusion reasons through existing SearchRight infrastructure. Wi-Fi CSI, RFID, UWB, multispectral, bed/mechanical sensing, and paediatric/neonatal populations remain gaps rather than negative findings.

## Admission rules

1. Metadata requires a primary source or an explicitly marked unverified discovery lead.
2. Acquisition requires current source-specific permission, immutable version/object identity and the pinned checksum required by the repository contract.
3. Analysis requires valid measurement semantics, participant/session grouping, pairing, timing, QC and a frozen task definition.
4. Publication requires applicable rights, privacy and scientific review. Model training and model-weight publication permissions are separately assessed; they are not inferred from public accessibility.
5. Patient recording, clinical deployment and institutional agreement execution are outside this public-data intake.

The discovery workstream acquired no physiological bytes and executed no research analysis. Subsequent execution status must be obtained from the programme's original receipts and readiness register, not inferred from this census.


## CORA source representation correction

The CORA API reports 98 files. Their repository representations sum to 32,435,335 bytes; preservation of the uploaded originals requires **32,448,215 bytes**. Dataverse ingested `Subject Information.xlsx` (35,069 bytes) into `Subject Information.tab` (22,189 bytes). Its published MD5 identifies the uploaded original. The manifest therefore requests file 403509 with `?format=original` and preserves the XLSX filename. No subject workbook or physiological recording was downloaded locally. The source README alone was retrieved and its published MD5 verified. [Dataverse's data access documentation](https://guides.dataverse.org/en/latest/api/dataaccess.html) distinguishes original downloads from generated tables, and its [checksum documentation](https://guides.dataverse.org/en/5.7/admin/troubleshooting.html) explains the original-file checksum.

The [format contract](../catalogue/cora120-format-contract.json) records the author-script evidence. `VitalSig` is displacement in millimetres; `Radar.fs` and `Radar.t_frame` identify its sampling and source relative clock. Reference channels retain `Fs_ecg`, `Fs_resp` and `Fs_pleth` separately. The author plotting code constructs reference time from one sample period, which is a derived convention rather than observed cross-device alignment. The reader preserves those distinctions and applies no alignment, resampling or signal estimation. Actions inspection returns only variable names, shapes and sampling metadata, alongside immutable original objects and integrity receipts. File inspection success does not admit a physiological benchmark.
