
#!/usr/bin/env python3
"""Actualiza Tickets en Docker Swarm mediante AWS Systems Manager."""

import argparse
import json
import re
import subprocess
import sys
import time

REGION = "us-east-1"
MANAGER_ID = "i-0eee76dbaf116e35e"
SERVICE = "eventpass_tickets_tickets"
DATABASE = "eventpass_tickets_postgres"

IMAGE_PATTERN = re.compile(
    r"966861314356\.dkr\.ecr\.us-east-1\.amazonaws\.com/"
    r"eventpass-tickets:[0-9a-f]{40}\Z"
)


def aws(*args):
    result = subprocess.run(
        ["aws", *args, "--region", REGION, "--output", "json"],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument(
        "--stack",
        required=True,
        choices=("eventpass_tickets",)
    )
    args = parser.parse_args()

    if not IMAGE_PATTERN.fullmatch(args.image):
        parser.error("Imagen ECR de Tickets no válida")

    registry = args.image.split("/")[0]

    command = f"""set -eu

docker service inspect {SERVICE} >/dev/null
docker service inspect {DATABASE} >/dev/null

previous=$(docker service inspect --format '{{{{.Spec.TaskTemplate.ContainerSpec.Image}}}}' {SERVICE})
echo "Imagen anterior: $previous"

aws ecr get-login-password --region {REGION} | docker login --username AWS --password-stdin {registry}

if ! docker service update \
    --with-registry-auth \
    --detach=false \
    --image '{args.image}' \
    {SERVICE}; then
    echo 'Error durante la actualización de Tickets' >&2
    exit 1
fi

current=$(docker service inspect --format '{{{{.Spec.TaskTemplate.ContainerSpec.Image}}}}' {SERVICE})

case "$current" in
    '{args.image}'|'{args.image}'@*) ;;
    *) echo 'La imagen desplegada no coincide' >&2; exit 1 ;;
esac

app=$(docker service ls --filter name={SERVICE} --format '{{{{.Replicas}}}}')
db=$(docker service ls --filter name={DATABASE} --format '{{{{.Replicas}}}}')

if [ "$app" != '2/2' ] || [ "$db" != '1/1' ]; then
    echo 'Las réplicas no están en el estado esperado' >&2
    exit 1
fi

docker service ls
echo 'Tickets actualizado correctamente'
"""

    sent = aws(
        "ssm", "send-command",
        "--instance-ids", MANAGER_ID,
        "--document-name", "AWS-RunShellScript",
        "--comment", "EventPass CD Tickets",
        "--timeout-seconds", "600",
        "--parameters", json.dumps({"commands": [command]}),
    )

    command_id = sent["Command"]["CommandId"]
    print(f"SSM command: {command_id}", flush=True)

    for _ in range(130):
        time.sleep(5)

        try:
            invocation = aws(
                "ssm", "get-command-invocation",
                "--command-id", command_id,
                "--instance-id", MANAGER_ID,
            )
        except subprocess.CalledProcessError:
            continue

        status = invocation["Status"]

        if status not in ("Pending", "InProgress", "Delayed"):
            print(invocation.get("StandardOutputContent", ""))

            if invocation.get("StandardErrorContent"):
                print(
                    invocation["StandardErrorContent"],
                    file=sys.stderr
                )

            if status != "Success" or invocation.get("ResponseCode") != 0:
                raise SystemExit(f"Despliegue SSM falló: {status}")

            return

    raise SystemExit(f"Tiempo agotado. Consulta SSM {command_id}")


if __name__ == "__main__":
    main()
