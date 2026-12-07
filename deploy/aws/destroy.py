#!/usr/bin/env python3
"""
Elimina los recursos creados por deploy/aws/provision.py.

Uso:
  backend\\.venv\\Scripts\\python.exe deploy\\aws\\destroy.py --yes

Opcional:
  --keep-bucket   Conserva el bucket S3 y sus archivos
  --keep-rds      Conserva la instancia RDS
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS_PATH = ROOT / "deploy" / "aws" / "outputs.json"


def log(msg: str) -> None:
    print(f"[destroy] {msg}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default=None)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--project", default="monitoreo-aire")
    parser.add_argument("--keep-bucket", action="store_true")
    parser.add_argument("--keep-rds", action="store_true")
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()

    if not args.yes:
        answer = input(
            f"Se eliminarán EC2, RDS, EIP y S3 del proyecto '{args.project}'. "
            "Escribe 'ELIMINAR' para continuar: "
        ).strip()
        if answer != "ELIMINAR":
            print("Cancelado.")
            return

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    ec2 = session.client("ec2")
    rds = session.client("rds")
    s3 = session.client("s3")

    # EC2
    reservations = ec2.describe_instances(
        Filters=[
            {"Name": "tag:Project", "Values": [args.project]},
            {"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped"]},
        ]
    )["Reservations"]
    instance_ids = [i["InstanceId"] for r in reservations for i in r["Instances"]]
    if instance_ids:
        log(f"Terminando EC2: {', '.join(instance_ids)}")
        ec2.terminate_instances(InstanceIds=instance_ids)
        ec2.get_waiter("instance_terminated").wait(
            InstanceIds=instance_ids, WaiterConfig={"Delay": 15, "MaxAttempts": 40}
        )
    else:
        log("No hay instancias EC2 del proyecto.")

    # EIP
    addresses = ec2.describe_addresses(
        Filters=[{"Name": "tag:Project", "Values": [args.project]}]
    )["Addresses"]
    for addr in addresses:
        if addr.get("AssociationId"):
            try:
                ec2.disassociate_address(AssociationId=addr["AssociationId"])
            except ClientError:
                pass
        try:
            ec2.release_address(AllocationId=addr["AllocationId"])
            log(f"Elastic IP liberada: {addr['PublicIp']}")
        except ClientError as exc:
            log(f"No se pudo liberar {addr.get('PublicIp')}: {exc}")

    # RDS
    if not args.keep_rds:
        identifier = f"{args.project}-db"
        try:
            rds.delete_db_instance(
                DBInstanceIdentifier=identifier,
                SkipFinalSnapshot=True,
                DeleteAutomatedBackups=True,
            )
            log(f"Eliminando RDS {identifier}...")
            rds.get_waiter("db_instance_deleted").wait(
                DBInstanceIdentifier=identifier, WaiterConfig={"Delay": 20, "MaxAttempts": 60}
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "DBInstanceNotFound":
                log(f"No se pudo eliminar RDS: {exc}")

    # Security groups (después de terminar EC2)
    for name in (f"{args.project}-ec2-sg", f"{args.project}-rds-sg"):
        try:
            groups = ec2.describe_security_groups(
                Filters=[{"Name": "group-name", "Values": [name]}]
            )["SecurityGroups"]
            for g in groups:
                ec2.delete_security_group(GroupId=g["GroupId"])
                log(f"Security Group eliminado: {name}")
        except ClientError as exc:
            log(f"No se pudo eliminar SG {name}: {exc}")

    # S3
    if not args.keep_bucket and OUTPUTS_PATH.exists():
        data = json.loads(OUTPUTS_PATH.read_text(encoding="utf-8"))
        bucket = data.get("s3_bucket")
        if bucket:
            try:
                paginator = s3.get_paginator("list_objects_v2")
                for page in paginator.paginate(Bucket=bucket):
                    objs = [{"Key": o["Key"]} for o in page.get("Contents", [])]
                    if objs:
                        s3.delete_objects(Bucket=bucket, Delete={"Objects": objs})
                s3.delete_bucket(Bucket=bucket)
                log(f"Bucket eliminado: {bucket}")
            except ClientError as exc:
                log(f"No se pudo eliminar el bucket {bucket}: {exc}")

    if OUTPUTS_PATH.exists():
        OUTPUTS_PATH.unlink()
        log("outputs.json eliminado.")
    log("Limpieza completada.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
