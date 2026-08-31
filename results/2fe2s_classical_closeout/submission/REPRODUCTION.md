# Reproduction

Use the exact execution source SHA `a451077d8e5ce9af442d3cd7746259098ba90f78`,
the live-QAT FCIDUMP SHA recorded in `HAMILTONIAN_CERTIFICATE.json`, and the
HPC virtual environment containing PySCF 2.14.0 and NumPy 2.5.2. Run the
production command from `chemistry/validate/certify_2fe2s_hpc.sh` with
`--save-ci-vector`, then run `certify_2fe2s_vector.py` against the durable
vector. The certificate must independently reconstruct the Rayleigh quotient;
the solver log is not authoritative.
