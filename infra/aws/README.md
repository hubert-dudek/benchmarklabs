# Reusable S3 storage for Databricks on AWS

This CloudFormation template is for a new, private bucket in the AWS account that pays for storage. The Databricks workspace may belong to a different AWS account. The template targets the commercial AWS partition. It has been checked offline and has not been deployed.

## Setup

1. In the storage account, deploy `unity-catalog.json` in the workspace region. For this pilot use `us-west-2`. Leave `ExternalId` empty. Use a unique role name and acknowledge the named IAM resource. CloudFormation generates the bucket name. Initially the role has no allow statement for assumption.
2. In the intended Databricks metastore, create a Unity Catalog storage credential for AWS IAM using the `StorageRoleArn` output. Record the external ID returned for this credential privately. The workspace ID and the AWS account ID cannot substitute for it.
3. Update the same stack with that external ID and the original role name. This adds trust for the commercial Unity Catalog principal and the role itself. Validate the credential in Databricks. The role can read and write this entire dedicated bucket. Keep unrelated data out of it.
4. Create a Unity Catalog external location for the `ExternalLocationUrl` output using the credential. Restrict the location and credential to the intended workspace and grant only the necessary permissions. Validate read, write, delete, list and self-assumption before use.
5. Create a new standard catalog with a unique managed storage path below the external location. Substitute the generated bucket name and choose a new catalog and run prefix for each independent pilot. Never repoint an existing catalog.

```sql
CREATE CATALOG benchmarklabs_mysql_run01
MANAGED LOCATION 's3://<bucket>/managed/mysql/run01/';

CREATE SCHEMA benchmarklabs_mysql_run01.cdc_hourly;
```

Reconcile billed S3 storage and requests in the storage account. Use Databricks billing tables for DBUs and exclude network costs from the comparison. Preserve the stack, storage credential and external location for future pilots. Remove only the pilot's dedicated data through the owning catalog. Do not delete objects directly under managed storage. The bucket is retained if the stack is removed. The role and bucket policy belong to the stack.

[Databricks S3 trust setup](https://docs.databricks.com/aws/en/connect/unity-catalog/cloud-storage/s3/s3-external-location-manual) · [Managed catalog storage](https://docs.databricks.com/aws/en/catalogs/create-catalog)
