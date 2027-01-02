# Use exactly the locked Python runtime and adapters in the reviewed authority.
ARG AUTHORITY_IMAGE
FROM ${AUTHORITY_IMAGE}
COPY --chmod=0444 scripts/connector_receiver.py scripts/connector_knowledge.py scripts/connector_sandbox.py scripts/connector_public_github.py /srv/scripts/
USER 65532:65532
ENTRYPOINT ["python", "-I", "-B"]
CMD ["/srv/scripts/connector_knowledge.py"]
