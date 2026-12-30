# Security and privacy

- Use a private Colab copy and a trusted runtime. Review the source before mounting Drive. Notebook code can read mounted files and granted secrets. Do not enable keys on edited, unknown or shared notebooks.
- The release contains no service credentials. Use Colab Secrets or a trusted shell secret manager. Keep notebook outputs, environments and workspace directories outside version control. Rotate any exposed key immediately.
- A topic query is sent to Wikipedia. NASA feed matching runs locally. Optional YouTube searches send a query to Google. Claude receives a plan brief and context only on an approved draft. Spiral receives the prompt during estimation and generation. Do not enter private data, credentials or identifiable details of children.
- Drive snapshots and MP4s are plaintext in your account. Restrict sharing. Event records store timestamps, identifiers and fixed event names. Private input may appear in job IDs, source reports or saved plans. Output URLs are never intentionally persisted.
- Optional GitHub snapshots use scrypt with a fresh salt and Fernet authenticated encryption from cryptography. Public ciphertext, size, paths, times, commit authors and history remain visible. Use a unique high-entropy passphrase and a dedicated repo if appropriate. Loss of the key makes remote recovery impossible. There is no protection against deletion or replay of a prior valid snapshot.
- For GitHub write access use only your own dedicated repository and a limited, expiring token. Do not attach a token for ordinary source restoration.
- A quote limit is a client check, not a guarantee of total spend. Use billing limits at each provider. Inspect your account after any ambiguous failure.
- The app never automatically publishes or deletes content. Before publishing, confirm originality, commercial permissions, audience settings and appropriate disclosure.
- Report vulnerabilities privately to the repository owner. Avoid posting exploit details, private data, raw logs or secrets in public issues.
