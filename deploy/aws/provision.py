#!/usr/bin/env python3
"""
Provisiona el Sistema de Monitoreo de Contaminación del Aire en AWS
(AWS Academy Learner Lab o cuenta personal).

Recursos creados (idempotente por nombre/tag):
  - Bucket S3 para archivos DEM
  - Security Group EC2  (22 desde tu IP, 80/443 público)
  - Security Group RDS  (5432 solo desde el SG de EC2)
  - RDS PostgreSQL 16   (PostGIS se activa con database/init_db.py)
  - Elastic IP
  - EC2 Ubuntu 24.04    (backend FastAPI + frontend React + Nginx)

La instancia se auto-despliega con user-data (deploy/ec2/bootstrap.sh), por lo
que no necesitas conectarte por SSH para dejarla funcionando.

Requisitos:
  - Credenciales AWS con permisos de EC2, RDS, S3, IAM (lectura) y EIP.
  - `boto3` instalado (ya está en backend/requirements.txt).

Uso típico (PowerShell):
  backend\\.venv\\Scripts\\python.exe deploy\\aws\\provision.py `
      --profile default --region us-east-1 --yes

Variables opcionales:
  --project            Prefijo de recursos (default: monitoreo-aire)
  --instance-type      Tipo EC2 (default: t3.medium)
  --db-class           Clase RDS (default: db.t3.micro)
  --db-mode            rds (default) o local (PostgreSQL+PostGIS en la EC2)
  --key-name           Key pair existente (default: vockey)
  --ssh-cidr           CIDR permitido para SSH (default: tu IP pública /32)
  --db-password        Contraseña maestra de RDS (default: se genera)
  --no-wait            No esperar a que la app responda por HTTP
  --branch             Rama del repositorio a desplegar (default: main)

Salida:
  deploy/aws/outputs.json  (incluye credenciales; NO se sube a Git)
"""

from __future__ import annotations

import argparse
import base64
import json
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP_PATH = ROOT / "deploy" / "ec2" / "bootstrap.sh"
OUTPUTS_PATH = ROOT / "deploy" / "aws" / "outputs.json"

REPO_URL = "https://github.com/ErnestoMG01/Sistema-de-monitoreo-de-contaminaci-n-de-aire.git"
UBUNTU_OWNER = "099720109477"
DEFAULT_PROJECT = "monitoreo-aire"


def log(msg: str) -> None:
    print(f"[provision] {msg}", flush=True)


def fail(msg: str, code: int = 1) -> None:
    print(f"\n[ERROR] {msg}\n", file=sys.stderr, flush=True)
    raise SystemExit(code)


def public_ip() -> str:
    try:
        with urllib.request.urlopen("https://checkip.amazonaws.com", timeout=10) as r:
            return r.read().decode().strip()
    except Exception:  # noqa: BLE001
        return ""


def ensure_security_group(ec2, vpc_id: str, name: str, description: str) -> str:
    existing = ec2.describe_security_groups(
        Filters=[
            {"Name": "group-name", "Values": [name]},
            {"Name": "vpc-id", "Values": [vpc_id]},
        ]
    )["SecurityGroups"]
    if existing:
        log(f"Security Group existente: {name} ({existing[0]['GroupId']})")
        return existing[0]["GroupId"]

    sg = ec2.create_security_group(
        GroupName=name,
        Description=description,
        VpcId=vpc_id,
        TagSpecifications=[
            {"ResourceType": "security-group", "Tags": [{"Key": "Name", "Value": name}]}
        ],
    )
    log(f"Security Group creado: {name} ({sg['GroupId']})")
    return sg["GroupId"]


def authorize(ec2, group_id: str, permissions: list[dict[str, Any]]) -> None:
    for perm in permissions:
        try:
            ec2.authorize_security_group_ingress(GroupId=group_id, IpPermissions=[perm])
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "InvalidPermission.Duplicate":
                raise


def ensure_s3_bucket(s3, bucket: str, region: str) -> None:
    try:
        s3.head_bucket(Bucket=bucket)
        log(f"Bucket S3 existente: {bucket}")
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code not in ("404", "NoSuchBucket", "NotFound"):
            raise
        kwargs: dict[str, Any] = {"Bucket": bucket}
        if region != "us-east-1":
            kwargs["CreateBucketConfiguration"] = {"LocationConstraint": region}
        s3.create_bucket(**kwargs)
        log(f"Bucket S3 creado: {bucket}")

    try:
        s3.put_public_access_block(
            Bucket=bucket,
            PublicAccessBlockConfiguration={
                "BlockPublicAcls": True,
                "IgnorePublicAcls": True,
                "BlockPublicPolicy": True,
                "RestrictPublicBuckets": True,
            },
        )
    except ClientError:
        pass

    cors_path = ROOT / "database" / "s3_cors_policy.json"
    if cors_path.exists():
        try:
            cors = json.loads(cors_path.read_text(encoding="utf-8"))
            rules = cors["CORSRules"] if isinstance(cors, dict) else cors
            s3.put_bucket_cors(Bucket=bucket, CORSConfiguration={"CORSRules": rules})
            log("CORS del bucket configurado.")
        except Exception as exc:  # noqa: BLE001
            log(f"Aviso: no se pudo configurar CORS del bucket ({exc}).")


def ensure_rds_subnet_group(rds, name: str, subnet_ids: list[str]) -> None:
    try:
        rds.describe_db_subnet_groups(DBSubnetGroupName=name)
        log(f"DB subnet group existente: {name}")
        return
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "DBSubnetGroupNotFoundFault":
            raise
    rds.create_db_subnet_group(
        DBSubnetGroupName=name,
        DBSubnetGroupDescription="Subredes por defecto para monitoreo-aire",
        SubnetIds=subnet_ids,
    )
    log(f"DB subnet group creado: {name}")


def ensure_rds(
    rds,
    identifier: str,
    subnet_group: str,
    security_group_id: str,
    password: str,
    db_class: str,
    project: str,
) -> dict[str, Any]:
    try:
        db = rds.describe_db_instances(DBInstanceIdentifier=identifier)["DBInstances"][0]
        log(f"RDS existente: {identifier} ({db['DBInstanceStatus']})")
        if db["DBInstanceStatus"] != "available":
            log("RDS aún no está disponible; esperando a que termine de crearse...")
            rds.get_waiter("db_instance_available").wait(
                DBInstanceIdentifier=identifier,
                WaiterConfig={"Delay": 20, "MaxAttempts": 90},
            )
            db = rds.describe_db_instances(DBInstanceIdentifier=identifier)[
                "DBInstances"
            ][0]
            log("RDS disponible.")
        return db
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "DBInstanceNotFound":
            raise

    log(f"Creando RDS {identifier} ({db_class}); esto puede tardar 10-15 minutos...")
    rds.create_db_instance(
        DBInstanceIdentifier=identifier,
        DBInstanceClass=db_class,
        Engine="postgres",
        MasterUsername="postgres",
        MasterUserPassword=password,
        DBName="monitoreo_aire",
        AllocatedStorage=20,
        StorageType="gp2",
        PubliclyAccessible=False,
        DBSubnetGroupName=subnet_group,
        VpcSecurityGroupIds=[security_group_id],
        BackupRetentionPeriod=0,
        MultiAZ=False,
        AutoMinorVersionUpgrade=True,
        DeletionProtection=False,
        Tags=[
            {"Key": "Project", "Value": project},
            {"Key": "Name", "Value": identifier},
        ],
    )
    waiter = rds.get_waiter("db_instance_available")
    waiter.wait(
        DBInstanceIdentifier=identifier,
        WaiterConfig={"Delay": 20, "MaxAttempts": 60},
    )
    log("RDS disponible.")
    return rds.describe_db_instances(DBInstanceIdentifier=identifier)["DBInstances"][0]


def ensure_elastic_ip(ec2, project: str, instance_id: str | None = None) -> dict[str, Any]:
    addresses = ec2.describe_addresses(
        Filters=[{"Name": "tag:Project", "Values": [project]}]
    )["Addresses"]
    for addr in addresses:
        if not addr.get("AssociationId") or (
            instance_id and addr.get("InstanceId") == instance_id
        ):
            log(f"Elastic IP reutilizada: {addr['PublicIp']}")
            return addr

    addr = ec2.allocate_address(
        Domain="vpc",
        TagSpecifications=[
            {"ResourceType": "elastic-ip", "Tags": [{"Key": "Project", "Value": project}]}
        ],
    )
    log(f"Elastic IP asignada: {addr['PublicIp']}")
    return addr


def find_ubuntu_ami(ec2) -> str:
    images = ec2.describe_images(
        Owners=[UBUNTU_OWNER],
        Filters=[
            {
                "Name": "name",
                "Values": ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"],
            },
            {"Name": "state", "Values": ["available"]},
            {"Name": "architecture", "Values": ["x86_64"]},
        ],
    )["Images"]
    if not images:
        fail("No se encontró una AMI de Ubuntu 24.04 en la región.")
    return sorted(images, key=lambda i: i["CreationDate"])[-1]["ImageId"]


def find_instance_profile() -> str | None:
    iam = boto3.client("iam")
    for name in ("LabInstanceProfile", "LabRole"):
        try:
            iam.get_instance_profile(InstanceProfileName=name)
            log(f"IAM instance profile detectado: {name}")
            return name
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("AccessDenied", "UnauthorizedOperation", "AccessDeniedException"):
                # En Learner Lab el usuario CLI no puede leer IAM, pero el perfil
                # LabInstanceProfile sí existe y es el que se debe adjuntar.
                log(
                    "IAM no legible con estas credenciales; se intentará "
                    "LabInstanceProfile y se reintentará sin perfil si falla."
                )
                return "LabInstanceProfile"
            continue
    log("Aviso: no se encontró LabInstanceProfile/LabRole; S3 usará almacenamiento local.")
    return None


def existing_instance(ec2, project: str) -> dict[str, Any] | None:
    reserv = ec2.describe_instances(
        Filters=[
            {"Name": "tag:Project", "Values": [project]},
            {"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped"]},
        ]
    )["Reservations"]
    for r in reserv:
        for inst in r["Instances"]:
            return inst
    return None


def build_user_data(
    env_content: str,
    repo_url: str,
    branch: str,
    db_mode: str = "rds",
    local_db_password: str = "",
) -> str:
    if not BOOTSTRAP_PATH.exists():
        fail(f"No se encontró {BOOTSTRAP_PATH}")
    script = BOOTSTRAP_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
    lines = script.splitlines()
    if lines and lines[0].startswith("#!"):
        lines = lines[1:]
    script = "\n".join(lines)
    env_b64 = base64.b64encode(env_content.encode("utf-8")).decode("ascii")

    user_data = f"""#!/bin/bash
set -e
export REPO_URL='{repo_url}'
export BRANCH='{branch}'
export APP_DIR='/opt/monitoreo'
export INIT_DB='1'
export DB_MODE='{db_mode}'
export LOCAL_DB_PASSWORD='{local_db_password}'
export ENV_B64='{env_b64}'
{script}
"""
    if len(user_data.encode("utf-8")) > 16000:
        fail(
            "El user-data supera los 16 KB. Reduce deploy/ec2/bootstrap.sh "
            "o mueve el script a S3."
        )
    return user_data


def wait_http(url: str, timeout_s: int = 1800) -> bool:
    log(f"Esperando a que responda {url} (máx. {timeout_s // 60} min)...")
    start = time.time()
    last = 0
    while time.time() - start < timeout_s:
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                body = r.read().decode("utf-8", "ignore")
                if r.status == 200 and '"database"' in body:
                    log(f"API en línea: {body.strip()}")
                    return True
        except Exception:  # noqa: BLE001
            pass
        elapsed = int(time.time() - start)
        if elapsed - last >= 60:
            log(f"  ... esperando ({elapsed}s)")
            last = elapsed
        time.sleep(10)
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Despliegue AWS del sistema de monitoreo")
    parser.add_argument("--profile", default=None, help="Perfil AWS CLI")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--project", default=DEFAULT_PROJECT)
    parser.add_argument("--instance-type", default="t3.medium")
    parser.add_argument("--db-class", default="db.t3.micro")
    parser.add_argument(
        "--db-mode",
        choices=["rds", "local"],
        default="rds",
        help="rds: RDS PostgreSQL gestionado | local: PostgreSQL+PostGIS en la EC2",
    )
    parser.add_argument("--key-name", default="vockey")
    parser.add_argument("--ssh-cidr", default=None, help="CIDR para SSH (por defecto tu IP/32)")
    parser.add_argument("--db-password", default=None)
    parser.add_argument("--branch", default="main")
    parser.add_argument("--no-wait", action="store_true")
    parser.add_argument("--recreate-ec2", action="store_true", help="Reemplaza la EC2 existente")
    parser.add_argument("--yes", action="store_true", help="No pedir confirmación")
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    try:
        identity = session.client("sts").get_caller_identity()
    except (NoCredentialsError, ClientError) as exc:
        fail(f"No hay credenciales AWS válidas: {exc}")

    account_id = identity["Account"]
    log(f"Cuenta AWS: {account_id} | Región: {args.region}")

    if not args.yes:
        answer = input(
            f"\nSe crearán recursos con costo en {args.region} (EC2, RDS, EIP, S3).\n"
            "Escribe 'si' para continuar: "
        ).strip().lower()
        if answer not in ("si", "sí", "yes", "y"):
            fail("Cancelado por el usuario.")

    ec2 = session.client("ec2")
    rds = session.client("rds")
    s3 = session.client("s3")

    # ------------------------- Red -------------------------
    vpcs = ec2.describe_vpcs(Filters=[{"Name": "isDefault", "Values": ["true"]}])["Vpcs"]
    if not vpcs:
        fail("No existe la VPC por defecto. Créala o adapta el script a tu VPC.")
    vpc_id = vpcs[0]["VpcId"]
    log(f"VPC por defecto: {vpc_id}")

    subnets = ec2.describe_subnets(Filters=[{"Name": "vpc-id", "Values": [vpc_id]}])["Subnets"]
    subnet_ids = sorted({s["SubnetId"] for s in subnets})
    azs = sorted({s["AvailabilityZone"] for s in subnets})
    if args.db_mode == "rds" and len(azs) < 2:
        fail("RDS necesita subredes en al menos 2 zonas de disponibilidad.")

    ssh_cidr = args.ssh_cidr
    if not ssh_cidr:
        ip = public_ip()
        ssh_cidr = f"{ip}/32" if ip else "0.0.0.0/0"
        if not ip:
            log("Aviso: no se pudo detectar tu IP; SSH quedará abierto a 0.0.0.0/0.")

    ec2_sg_name = f"{args.project}-ec2-sg"
    ec2_sg = ensure_security_group(ec2, vpc_id, ec2_sg_name, "Acceso web y SSH al backend")
    rds_sg = None
    if args.db_mode == "rds":
        rds_sg = ensure_security_group(
            ec2, vpc_id, f"{args.project}-rds-sg", "PostgreSQL solo desde EC2"
        )

    authorize(
        ec2,
        ec2_sg,
        [
            {
                "IpProtocol": "tcp",
                "FromPort": 22,
                "ToPort": 22,
                "IpRanges": [{"CidrIp": ssh_cidr, "Description": "SSH administrador"}],
            },
            {
                "IpProtocol": "tcp",
                "FromPort": 80,
                "ToPort": 80,
                "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "HTTP"}],
            },
            {
                "IpProtocol": "tcp",
                "FromPort": 443,
                "ToPort": 443,
                "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "HTTPS"}],
            },
        ],
    )
    if rds_sg:
        authorize(
            ec2,
            rds_sg,
            [
                {
                    "IpProtocol": "tcp",
                    "FromPort": 5432,
                    "ToPort": 5432,
                    "UserIdGroupPairs": [{"GroupId": ec2_sg, "Description": "Backend EC2"}],
                }
            ],
        )

    # ------------------------- S3 -------------------------
    bucket = f"{args.project}-dem-{account_id}-{args.region}"
    ensure_s3_bucket(s3, bucket, args.region)

    # ------------------------- RDS -------------------------
    db_password = args.db_password
    if not db_password and OUTPUTS_PATH.exists():
        try:
            previous = json.loads(OUTPUTS_PATH.read_text(encoding="utf-8"))
            db_password = previous.get("db_password") or previous.get("rds_password")
        except Exception:  # noqa: BLE001
            db_password = None
    db_password = db_password or secrets.token_urlsafe(24)

    # Persiste la contraseña antes de crear RDS: si el script se interrumpe,
    # el reintento debe usar exactamente la misma (RDS no la revela después).
    try:
        state = (
            json.loads(OUTPUTS_PATH.read_text(encoding="utf-8"))
            if OUTPUTS_PATH.exists()
            else {}
        )
    except Exception:  # noqa: BLE001
        state = {}
    state.update(
        {
            "db_mode": args.db_mode,
            "db_password": db_password,
            "db_identifier": f"{args.project}-db",
        }
    )
    OUTPUTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUTS_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")

    if args.db_mode == "rds":
        subnet_group = f"{args.project}-subnets"
        ensure_rds_subnet_group(rds, subnet_group, subnet_ids)
        db_identifier = f"{args.project}-db"
        db = ensure_rds(
            rds,
            db_identifier,
            subnet_group,
            rds_sg,
            db_password,
            args.db_class,
            args.project,
        )
        endpoint = db.get("Endpoint", {}).get("Address")
        if not endpoint:
            # Si aún no está disponible el endpoint, esperamos
            db = rds.describe_db_instances(DBInstanceIdentifier=db_identifier)[
                "DBInstances"
            ][0]
            endpoint = db["Endpoint"]["Address"]
        log(f"RDS endpoint: {endpoint}:5432")
    else:
        db_identifier = "local"
        endpoint = "localhost"
        log("Modo base de datos local: PostgreSQL + PostGIS en la EC2.")

    # ------------------------- EC2 -------------------------
    inst = existing_instance(ec2, args.project)
    if inst and args.recreate_ec2:
        log(f"Reemplazando EC2 existente {inst['InstanceId']}...")
        ec2.terminate_instances(InstanceIds=[inst["InstanceId"]])
        ec2.get_waiter("instance_terminated").wait(
            InstanceIds=[inst["InstanceId"]], WaiterConfig={"Delay": 10, "MaxAttempts": 40}
        )
        inst = None

    eip = ensure_elastic_ip(
        ec2, args.project, instance_id=inst["InstanceId"] if inst else None
    )
    public = eip["PublicIp"]

    quoted_password = urllib.parse.quote(db_password, safe="")
    if args.db_mode == "rds":
        db_url = (
            f"postgresql://postgres:{quoted_password}@{endpoint}:5432/"
            "monitoreo_aire?sslmode=require"
        )
    else:
        db_url = (
            f"postgresql://postgres:{quoted_password}@localhost:5432/monitoreo_aire"
        )
    env_content = f"""DATABASE_URL={db_url}
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_SESSION_TOKEN=
AWS_REGION={args.region}
S3_BUCKET_NAME={bucket}
JWT_SECRET_KEY={secrets.token_urlsafe(48)}
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480
CORS_ORIGINS=http://{public},http://{public}.nip.io,http://localhost:5173,http://localhost:4173
"""

    if inst:
        log(f"Instancia EC2 existente: {inst['InstanceId']} ({inst['State']['Name']})")
        instance_id = inst["InstanceId"]
        if inst["State"]["Name"] == "stopped":
            ec2.start_instances(InstanceIds=[instance_id])
            ec2.get_waiter("instance_running").wait(InstanceIds=[instance_id])
    else:
        ami = find_ubuntu_ami(ec2)
        log(f"AMI Ubuntu 24.04: {ami}")

        try:
            ec2.describe_key_pairs(KeyNames=[args.key_name])
            key_name = args.key_name
        except ClientError:
            log(f"Aviso: el key pair '{args.key_name}' no existe; se lanzará sin SSH.")
            key_name = None

        profile = find_instance_profile()
        user_data = build_user_data(
            env_content,
            REPO_URL,
            args.branch,
            db_mode=args.db_mode,
            local_db_password=db_password if args.db_mode == "local" else "",
        )

        kwargs: dict[str, Any] = {
            "ImageId": ami,
            "InstanceType": args.instance_type,
            "MinCount": 1,
            "MaxCount": 1,
            "SecurityGroupIds": [ec2_sg],
            "UserData": user_data,
            "BlockDeviceMappings": [
                {
                    "DeviceName": "/dev/sda1",
                    "Ebs": {
                        "VolumeSize": 30,
                        "VolumeType": "gp3",
                        "DeleteOnTermination": True,
                    },
                }
            ],
            "MetadataOptions": {
                "HttpTokens": "required",
                "HttpEndpoint": "enabled",
                "HttpPutResponseHopLimit": 2,
            },
            "TagSpecifications": [
                {
                    "ResourceType": "instance",
                    "Tags": [
                        {"Key": "Name", "Value": f"{args.project}-app"},
                        {"Key": "Project", "Value": args.project},
                    ],
                },
                {
                    "ResourceType": "volume",
                    "Tags": [{"Key": "Project", "Value": args.project}],
                },
            ],
        }
        if key_name:
            kwargs["KeyName"] = key_name
        if profile:
            kwargs["IamInstanceProfile"] = {"Name": profile}

        log(f"Lanzando EC2 {args.instance_type}...")
        try:
            reservation = ec2.run_instances(**kwargs)
        except ClientError as exc:
            if "IamInstanceProfile" in kwargs and "Invalid IAM Instance Profile" in str(exc):
                log("El perfil IAM no existe o no es accesible; se lanza sin perfil.")
                kwargs.pop("IamInstanceProfile", None)
                reservation = ec2.run_instances(**kwargs)
            else:
                raise
        instance_id = reservation["Instances"][0]["InstanceId"]
        ec2.get_waiter("instance_running").wait(
            InstanceIds=[instance_id], WaiterConfig={"Delay": 10, "MaxAttempts": 60}
        )
        log(f"EC2 en ejecución: {instance_id}")

    # Asociar EIP (idempotente)
    eip_state = ec2.describe_addresses(AllocationIds=[eip["AllocationId"]])["Addresses"][0]
    if eip_state.get("InstanceId") != instance_id:
        if eip_state.get("AssociationId"):
            ec2.disassociate_address(AssociationId=eip_state["AssociationId"])
        ec2.associate_address(InstanceId=instance_id, AllocationId=eip["AllocationId"])
        log(f"Elastic IP asociada a {instance_id}: {public}")

    outputs = {
        "region": args.region,
        "account_id": account_id,
        "app_url": f"http://{public}/",
        "docs_url": f"http://{public}/docs",
        "health_url": f"http://{public}/api/health",
        "public_ip": public,
        "instance_id": instance_id,
        "instance_type": args.instance_type,
        "db_mode": args.db_mode,
        "db_identifier": db_identifier,
        "db_endpoint": endpoint,
        "db_database": "monitoreo_aire",
        "db_user": "postgres",
        "db_password": db_password,
        "s3_bucket": bucket,
        "ssh": (
            f"ssh -i labsuser.pem ubuntu@{public}"
            if args.key_name
            else "Sin key pair: usa EC2 Instance Connect / SSM si está disponible."
        ),
        "demo_users": {
            "ADMIN": "admin@aire.mx / Admin123!",
            "TECNICO": "tecnico@aire.mx / Tecnico123!",
            "ANALISTA": "analista@aire.mx / Analista123!",
            "CONSULTA": "consulta@aire.mx / Consulta123!",
        },
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    OUTPUTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUTS_PATH.write_text(json.dumps(outputs, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        OUTPUTS_PATH.chmod(0o600)
    except OSError:
        pass

    print("\n" + "=" * 70)
    print(" DESPLIEGUE AWS")
    print("=" * 70)
    print(f"  App:      {outputs['app_url']}")
    print(f"  Swagger:  {outputs['docs_url']}")
    print(f"  Health:   {outputs['health_url']}")
    if args.db_mode == "rds":
        print(f"  RDS:      {endpoint}:5432 / monitoreo_aire")
    else:
        print(f"  DB:       PostgreSQL local en la EC2 / monitoreo_aire")
    print(f"  S3:       {bucket}")
    print(f"  EC2:      {instance_id} ({args.instance_type})")
    print(f"  SSH:      {outputs['ssh']}")
    print("\n  Usuarios demo:")
    for rol, cred in outputs["demo_users"].items():
        print(f"    {rol:<9} {cred}")
    print(f"\n  Credenciales guardadas en: {OUTPUTS_PATH}")
    print("=" * 70)

    if not args.no_wait:
        if not wait_http(outputs["health_url"]):
            log("La app aún no responde. Revisa el log de cloud-init en la instancia:")
            log(f"  {outputs['ssh']}")
            log("  sudo tail -f /var/log/monitoreo-bootstrap.log")
            try:
                out = ec2.get_console_output(InstanceId=instance_id)
                tail = (out.get("Output") or "")[-4000:]
                if tail:
                    print("\n--- Últimas líneas de la consola EC2 ---")
                    print(tail)
            except ClientError:
                pass
            raise SystemExit(2)


if __name__ == "__main__":
    main()
