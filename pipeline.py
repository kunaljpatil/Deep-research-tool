from agents import build_reader_agent, build_search_agent, write_chain, critic_chain


import warnings

warnings.filterwarnings(
    "ignore",
    message="Model .* uses fixed sampling defaults.*",
    category=UserWarning
)

def run_research_pipeline(topic : str):
    '''This Function is use to run all required function at all in one command!!!!'''
    state= {}
    
    
    # Search agent working 
    
    search_agent = build_search_agent()
    search_results = search_agent.invoke({
    "messages": [
        {"role": "user","content": f"Find recent, reliable and detailed information about: {topic}"}
    ]})
    state['search_result'] = search_results['messages'][-1].content  
    
    
    # print("\n search result ",state['search_result'])
    

    # Reader agent working 
    
    reader_agent = build_reader_agent()
    reader_result = reader_agent.invoke({
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Based on the following search results about '{topic}', "
                    f"pick the most relevant URL and scrape it for deeper content.\n\n"
                    f"Search Results:\n{state['search_result'][:800]}"
                )
            }
        ]
    })
    
    state['scraped_content'] = reader_result['messages'][-1].content

    # print("\nscraped content: \n", state['scraped_content'])
      
    
    # Writer Chain working 
    print('\n'+"="*50)
    print('STEP 1 = Writer Agent Working!!!!')       
    print('\n'+"="*50)
    
    research_combined = (
        f'SEARCH RESULTS : \n {state['search_result']}\n\n'
        f'SCRAP CONTENT : \n {state['scraped_content']}'
    )
    
    
    state['report'] = write_chain.invoke({
        'topic': topic ,
        'research': research_combined
    })
    
    print('\nFINAL REPORT\n', state['report'])
        
    
    #Critic Chain working 
    print('\n'+"="*50)
    print('STEP 2 = Critic Agent Analyzing !!!!')              
    print('\n'+"="*50)
    
    
    state['feedback'] = critic_chain.invoke({
        'report': state['report']
    })
    
    
    print('\nnCritic Report\n', state['feedback'])

    return state 


if __name__ == "__main__":
    topic = input("\n Enter a research topic : ")
    run_research_pipeline(topic)