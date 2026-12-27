/* Read compiled policy labels through libsepol; never load policy into a kernel. */
#include <stdio.h>
#include <stdlib.h>
#include <sepol/sepol.h>
#include <sepol/policydb/services.h>

int main(int argc, char **argv) {
    if (argc != 5) {
        fputs("usage: r9-genfs policy filesystem path class\n", stderr);
        return 2;
    }
    FILE *file = fopen(argv[1], "rb");
    if (!file) {
        perror("policy");
        return 1;
    }
    int result = sepol_set_policydb_from_file(file);
    fclose(file);
    sepol_security_class_t cls;
    sepol_security_id_t sid;
    sepol_security_context_t context = NULL;
    size_t length = 0;
    if (result || sepol_string_to_security_class(argv[4], &cls) ||
        sepol_genfs_sid(argv[2], argv[3], cls, &sid) ||
        sepol_sid_to_context(sid, &context, &length)) {
        fputs("cannot resolve compiled genfs label\n", stderr);
        free(context);
        return 1;
    }
    puts(context);
    free(context);
    return 0;
}
