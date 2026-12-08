"""Guard the reply credential from entering the public source tree."""
from pathlib import Path
import unittest

import release_builder


class PrivateCredentialTests(unittest.TestCase):
    def test_release_requires_private_credential(self):
        with self.assertRaisesRegex(ValueError, 'bundled_reply_credential_required'):
            release_builder.build(
                Path('missing-root'), Path('output'), Path('public'))

    def test_public_tree_excludes_private_credential_path(self):
        self.assertEqual(
            release_builder.BUNDLED_REPLY_CREDENTIAL,
            'scripts/combined_reply/backend/references/cloud-client.json')


if __name__ == '__main__':
    unittest.main()
