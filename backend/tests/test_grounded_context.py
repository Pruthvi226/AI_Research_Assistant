import unittest
from unittest.mock import Mock
from agents.rag_agent import RAGRetrievalAgent


class GroundingTest(unittest.TestCase):
    def test_excluded_source_cannot_be_cited(self):
        visible = '[Source 1 | Paper | page 1 | chunk 1]'
        hidden = '[Source 2 | Paper | page 2 | chunk 2]'
        qa = Mock()
        qa.get_relevant_chunks.return_value = [visible, hidden]
        qa.source_citations.side_effect = lambda chunks: chunks
        qa.answer.return_value = ('extract', [visible])
        provider = Mock(is_available=True)
        agent = RAGRetrievalAgent(qa, lambda: provider, lambda *_: 2, lambda chunks: chunks[0])
        for response in (hidden, 'uncited'):
            provider.answer_question.return_value = response
            self.assertEqual(agent.run('what?', 'session', 'user')['response'], 'extract')
        provider.answer_question.return_value = visible
        self.assertEqual(agent.run('what?', 'session', 'user')['artifacts']['mode'], 'gemini')

    def test_check_all_owners_before_reusing_an_index(self):
        from unittest.mock import patch
        import app
        with patch.object(app, '_active_index_key', 'first,second'), patch.object(
            app.db, 'get_document', side_effect=[{'filename': 'owned'}, None]
        ) as lookup:
            with self.assertRaises(ValueError):
                app.ensure_search_index(['first', 'second'], 'reader')
            lookup.assert_called_with('second', 'reader')
