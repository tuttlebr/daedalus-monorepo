"""Inspect the actual offline Helm renders at both stages of the G1 rollout."""

import unittest

import connector_g1_resources as g1

AUTHORITY = "daedalus-connector-authority-g1"
RECEIVER = "daedalus-connector-g1-receiver"
LABEL = "app.kubernetes.io/name"
SETTINGS = dict(
    image="registry.example:5000/authority@sha256:" + "a" * 64,
    version="0123456789abcdef" * 4,
    address="10.43.15.9",
    github_ip="140.82.121.6",
    repository="example/repository",
)


class GitHubResources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resources = g1.render(**SETTINGS, enabled=True)
        cls.spec = {
            (r["kind"], r["metadata"]["name"]): r.get("spec", {}) for r in cls.resources
        }

    def test_access_stage_does_not_start_workloads_or_create_credentials(self):
        staged = g1.render(**SETTINGS, enabled=False)
        self.assertEqual(
            staged, [r for r in self.resources if r["kind"] != "Deployment"]
        )
        self.assertCountEqual(
            [r["kind"] for r in staged],
            ["ServiceAccount", "Service", "NetworkPolicy", "NetworkPolicy"],
        )
        self.assertEqual(len(self.resources), 6)
        for resource in self.resources:
            self.assertEqual(resource["metadata"]["namespace"], "daedalus")
            if resource["kind"] == "ServiceAccount":
                self.assertEqual(resource["metadata"]["name"], g1.RELEASE)
                self.assertIs(resource["automountServiceAccountToken"], False)

    def test_only_authority_to_receiver_and_receiver_to_public_pin(self):
        service = self.spec["Service", RECEIVER]
        self.assertEqual(service["type"], "ClusterIP")
        self.assertEqual(service["clusterIP"], SETTINGS["address"])
        self.assertEqual(service["selector"], {LABEL: RECEIVER})
        self.assertEqual(
            service["ports"],
            [dict(name="https", protocol="TCP", port=8443, targetPort=8443)],
        )

        def pod(name):
            return {"matchLabels": {LABEL: name}}

        authority = self.spec["NetworkPolicy", AUTHORITY]
        receiver = self.spec["NetworkPolicy", RECEIVER]
        for name, spec in ((AUTHORITY, authority), (RECEIVER, receiver)):
            self.assertCountEqual(spec["policyTypes"], ["Ingress", "Egress"])
            self.assertEqual(spec["podSelector"], pod(name))
            deployment = self.spec["Deployment", name]
            self.assertEqual(deployment["selector"], pod(name))
            self.assertEqual(
                deployment["template"]["metadata"]["labels"], {LABEL: name}
            )
        internal = [dict(port=8443, protocol="TCP")]
        self.assertEqual(authority["ingress"], [])
        self.assertEqual(
            authority["egress"],
            [{"to": [{"podSelector": pod(RECEIVER)}], "ports": internal}],
        )
        self.assertEqual(
            receiver["ingress"],
            [{"from": [{"podSelector": pod(AUTHORITY)}], "ports": internal}],
        )
        self.assertEqual(
            receiver["egress"],
            [
                {
                    "to": [{"ipBlock": {"cidr": SETTINGS["github_ip"] + "/32"}}],
                    "ports": [dict(port=443, protocol="TCP")],
                }
            ],
        )

    def test_nonroot_pods_isolate_client_state_and_receiver_code(self):
        suffix = SETTINGS["version"][:16]
        for name in (AUTHORITY, RECEIVER):
            deployment = self.spec["Deployment", name]
            self.assertEqual(deployment["replicas"], 1)
            self.assertEqual(deployment["strategy"]["type"], "Recreate")
            template = deployment["template"]
            self.assertEqual(
                template["metadata"]["annotations"][
                    "daedalus.ai/connector-review-sha256"
                ],
                SETTINGS["version"],
            )
            spec = template["spec"]
            self.assertEqual(spec["serviceAccountName"], g1.RELEASE)
            self.assertIs(spec["automountServiceAccountToken"], False)
            self.assertIs(spec["enableServiceLinks"], False)
            self.assertEqual(spec["dnsPolicy"], "None")
            self.assertEqual(spec["dnsConfig"]["nameservers"], ["127.0.0.1"])
            self.assertEqual(spec["securityContext"]["runAsUser"], 65532)
            self.assertEqual(
                spec["securityContext"]["seccompProfile"]["type"], "RuntimeDefault"
            )
            (container,) = spec["containers"]
            self.assertEqual(container["image"], SETTINGS["image"])
            self.assertEqual(
                container["securityContext"],
                {
                    "allowPrivilegeEscalation": False,
                    "readOnlyRootFilesystem": True,
                    "capabilities": {"drop": ["ALL"]},
                },
            )
            volumes = {v["name"]: v for v in spec["volumes"]}
            mounts = {
                m["mountPath"]: volumes[m["name"]] for m in container["volumeMounts"]
            }
            for item in container["volumeMounts"]:
                if item["name"] not in ("state", "runtime"):
                    self.assertIs(item["readOnly"], True)
            for key in ("trust", "release"):
                self.assertEqual(
                    mounts["/" + key]["secret"]["secretName"],
                    f"{g1.RELEASE}-{key}-{suffix}",
                )
            if name == AUTHORITY:
                self.assertNotIn("ports", container)
                self.assertEqual(
                    set(mounts),
                    {
                        "/release",
                        "/trust",
                        "/clients",
                        "/state",
                        "/store-key",
                        "/runtime",
                    },
                )
                self.assertEqual(
                    mounts["/state"]["persistentVolumeClaim"]["claimName"],
                    g1.RELEASE + "-state",
                )
                self.assertIn("/runtime/private/authority.sock", container["args"][0])
            else:
                self.assertEqual(
                    set(mounts),
                    {"/release", "/trust", "/access", "/srv/scripts", "/tls"},
                )
                self.assertEqual(
                    mounts["/srv/scripts"]["configMap"]["name"],
                    f"{g1.RELEASE}-code-{suffix}",
                )
                self.assertEqual(
                    container["command"] + container["args"],
                    [
                        "python",
                        "-I",
                        "-B",
                        "/srv/scripts/connector_public_github.py",
                        "--github-ip",
                        SETTINGS["github_ip"],
                        "--repository",
                        SETTINGS["repository"],
                    ],
                )

    def test_zero_digest_placeholder_and_rejection_of_unsafe_settings(self):
        preview = g1.render(**dict(SETTINGS, version="0" * 64), enabled=True)
        for deployment in (o for o in preview if o["kind"] == "Deployment"):
            self.assertEqual(
                deployment["spec"]["template"]["metadata"]["annotations"][
                    "daedalus.ai/connector-review-sha256"
                ],
                "0" * 64,
            )
        for override in (
            dict(address=""),
            dict(address="8.8.8.8"),
            dict(address="127.0.0.1"),
            dict(github_ip="api.github.com"),
            dict(github_ip="10.0.0.1"),
            dict(github_ip="169.254.169.254"),
            dict(github_ip="224.0.0.1"),
            dict(version="HEAD"),
            dict(image="registry.example:latest"),
            dict(repository="example/.."),
            dict(repository="example/a/path"),
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                g1.values(**{**SETTINGS, **override}, enabled=False)
